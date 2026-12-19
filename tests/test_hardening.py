import contextlib
import io
import json
import tempfile
import traceback
import unittest
from pathlib import Path
from unittest import mock

from envguard.cli import (
    EnvGuardError,
    EnvGuardFileNotFoundError,
    EnvGuardValueError,
    load_schema_file,
    main,
    parse_env_file,
    validate_against_schema,
    validate_schema_structure,
    validate_type,
)


def _run_cli(argv: list[str]) -> tuple[int, str, str, str]:
    """Invoke main(argv) and capture (exit_code, stdout, stderr, traceback_text)."""
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    tb_text = ""
    exit_code = -1
    try:
        with (
            contextlib.redirect_stdout(stdout_buf),
            contextlib.redirect_stderr(stderr_buf),
        ):
            exit_code = main(argv)
    except BaseException:
        tb_text = traceback.format_exc()
    return exit_code, stdout_buf.getvalue(), stderr_buf.getvalue(), tb_text


class TestEnvGuardHardening(unittest.TestCase):
    def test_parse_matched_quotes_and_preserves_inner_or_mismatched_quotes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_path = Path(tmp) / ".env"
            env_path.write_text(
                "\n".join(
                    [
                        'DOUBLE_QUOTED="dummy_val_1"',
                        "SINGLE_QUOTED='dummy_val_2'",
                        'INNER_QUOTES=""dummy_val_3""',
                        "MISMATCHED=\"dummy_val_4'",
                        'HAS_EQUALS="dummy=val=5"',
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            parsed = parse_env_file(env_path)
            self.assertEqual(parsed["DOUBLE_QUOTED"], "dummy_val_1")
            self.assertEqual(parsed["SINGLE_QUOTED"], "dummy_val_2")
            self.assertEqual(parsed["INNER_QUOTES"], '"dummy_val_3"')
            self.assertEqual(parsed["MISMATCHED"], "\"dummy_val_4'")
            self.assertEqual(parsed["HAS_EQUALS"], "dummy=val=5")

    def test_parse_utf8_bom_in_env_and_schema(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_path = tmp_path / ".env"
            schema_path = tmp_path / ".env.schema.json"

            env_path.write_bytes("\ufeffPORT=8080\n".encode("utf-8"))
            schema_path.write_bytes(
                '\ufeff{"PORT": {"required": true, "type": "int"}}\n'.encode("utf-8")
            )

            parsed = parse_env_file(env_path)
            self.assertEqual(parsed, {"PORT": "8080"})

            exit_code, stdout_text, stderr_text, tb_text = _run_cli(
                ["validate", "--env", str(env_path), "--schema", str(schema_path)]
            )
            self.assertEqual(tb_text, "")
            self.assertEqual(exit_code, 0)
            self.assertIn("OK:", stdout_text)
            self.assertEqual(stderr_text, "")

    def test_malformed_syntax_does_not_echo_dummy_markers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            marker_missing_eq = "DUMMY_MARKER_NO_EQUALS_101"
            bad_eq_file = tmp_path / ".env.noeq"
            bad_eq_file.write_text(f"{marker_missing_eq}\n", encoding="utf-8")

            with self.assertRaises(EnvGuardValueError) as ctx1:
                parse_env_file(bad_eq_file)
            self.assertNotIn(marker_missing_eq, str(ctx1.exception))

            exit_code1, out1, err1, tb1 = _run_cli(
                ["diff", "--env", str(bad_eq_file), "--example", str(bad_eq_file)]
            )
            self.assertEqual(tb1, "")
            self.assertEqual(exit_code1, 2)
            self.assertNotIn(marker_missing_eq, out1 + err1)

            marker_empty_key = "DUMMY_MARKER_EMPTY_KEY_202"
            empty_key_file = tmp_path / ".env.emptykey"
            empty_key_file.write_text(f"={marker_empty_key}\n", encoding="utf-8")

            with self.assertRaises(EnvGuardValueError) as ctx2:
                parse_env_file(empty_key_file)
            self.assertNotIn(marker_empty_key, str(ctx2.exception))

            exit_code2, out2, err2, tb2 = _run_cli(
                [
                    "diff",
                    "--env",
                    str(empty_key_file),
                    "--example",
                    str(empty_key_file),
                ]
            )
            self.assertEqual(tb2, "")
            self.assertEqual(exit_code2, 2)
            self.assertNotIn(marker_empty_key, out2 + err2)

    def test_bad_unicode_in_env_and_schema_returns_exit_2_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bad_env = tmp_path / ".env.bin"
            bad_schema = tmp_path / "bad.schema.json"
            good_env = tmp_path / ".env.ok"
            good_schema = tmp_path / "ok.schema.json"

            bad_env.write_bytes(b"\xff\xfe\xfdDUMMY_BIN_MARKER\x80")
            bad_schema.write_bytes(b"\xff\xfe\xfdDUMMY_SCHEMA_BIN\x80")
            good_env.write_text("PORT=8080\n", encoding="utf-8")
            good_schema.write_text(
                json.dumps({"PORT": {"required": True, "type": "int"}}),
                encoding="utf-8",
            )

            with self.assertRaises(EnvGuardError):
                parse_env_file(bad_env)

            exit_code1, out1, err1, tb1 = _run_cli(
                ["validate", "--env", str(bad_env), "--schema", str(good_schema)]
            )
            self.assertEqual(tb1, "")
            self.assertEqual(exit_code1, 2)
            self.assertIn("UTF-8", err1)
            self.assertNotIn("DUMMY_BIN_MARKER", out1 + err1)

            with self.assertRaises(EnvGuardError):
                load_schema_file(bad_schema)

            exit_code2, out2, err2, tb2 = _run_cli(
                ["validate", "--env", str(good_env), "--schema", str(bad_schema)]
            )
            self.assertEqual(tb2, "")
            self.assertEqual(exit_code2, 2)
            self.assertIn("UTF-8", err2)
            self.assertNotIn("DUMMY_SCHEMA_BIN", out2 + err2)

    def test_malformed_schema_structures_and_invalid_json(self) -> None:
        with self.assertRaises(EnvGuardError):
            validate_schema_structure(["not", "an", "object"])
        with self.assertRaises(EnvGuardError):
            validate_schema_structure({"": {"required": True, "type": "string"}})
        with self.assertRaises(EnvGuardError):
            validate_schema_structure({"PORT": "int"})
        with self.assertRaises(EnvGuardError):
            validate_schema_structure({"PORT": {"required": "yes", "type": "int"}})
        with self.assertRaises(EnvGuardError):
            validate_schema_structure({"PORT": {"required": True, "type": 123}})

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_path = tmp_path / ".env"
            dummy_marker = "DUMMY_ENV_PASSED_AS_SCHEMA_303"
            env_path.write_text(f"APP_KEY={dummy_marker}\n", encoding="utf-8")

            # Passing a .env file as --schema must fail with exit code 2 without echoing contents
            exit_code, out_text, err_text, tb_text = _run_cli(
                ["validate", "--env", str(env_path), "--schema", str(env_path)]
            )
            self.assertEqual(tb_text, "")
            self.assertEqual(exit_code, 2)
            self.assertIn("Invalid JSON in schema file", err_text)
            self.assertNotIn(dummy_marker, out_text + err_text)

    def test_unsupported_schema_type_rejected_even_when_key_absent_and_not_echoed(
        self,
    ) -> None:
        fake_type = "DUMMY_UNSUPPORTED_TYPE_404"
        schema = {
            "OPTIONAL_ABSENT_KEY": {"required": False, "type": fake_type},
        }

        with self.assertRaises(EnvGuardError) as ctx:
            validate_against_schema({}, schema)
        self.assertNotIn(fake_type, str(ctx.exception))
        self.assertIn("OPTIONAL_ABSENT_KEY", str(ctx.exception))

        direct_err = validate_type("OPTIONAL_ABSENT_KEY", "dummy_val", fake_type)
        self.assertIsNotNone(direct_err)
        assert direct_err is not None
        self.assertNotIn(fake_type, direct_err)
        self.assertNotIn("dummy_val", direct_err)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_path = tmp_path / ".env"
            schema_path = tmp_path / ".env.schema.json"
            env_path.write_text("OTHER_KEY=dummy\n", encoding="utf-8")
            schema_path.write_text(json.dumps(schema), encoding="utf-8")

            exit_code, out_text, err_text, tb_text = _run_cli(
                ["validate", "--env", str(env_path), "--schema", str(schema_path)]
            )
            self.assertEqual(tb_text, "")
            self.assertEqual(exit_code, 2)
            self.assertNotIn(fake_type, out_text + err_text)
            self.assertIn("OPTIONAL_ABSENT_KEY", err_text)

    def test_invalid_url_ports_and_hosts_do_not_leak_markers(self) -> None:
        cases = [
            ("FAKE_PORT_TEXT_505", "https://example.com:FAKE_PORT_TEXT_505/path"),
            ("FAKE_BRACKET_606", "https://[FAKE_BRACKET_606/path"),
            ("70000", "https://example.com:70000/path"),
            ("0", "https://example.com:0/path"),
            (":80", "https://:80/path"),
        ]

        for marker, bad_url in cases:
            err = validate_type("SERVICE_URL", bad_url, "url")
            self.assertEqual(err, "Key 'SERVICE_URL' must be a valid http/https URL")
            assert err is not None
            self.assertNotIn(marker, err)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_path = tmp_path / ".env"
            schema_path = tmp_path / ".env.schema.json"
            port_marker = "FAKE_PORT_MARKER_707"
            env_path.write_text(
                f"SERVICE_URL=https://example.com:{port_marker}/api\n",
                encoding="utf-8",
            )
            schema_path.write_text(
                json.dumps({"SERVICE_URL": {"required": True, "type": "url"}}),
                encoding="utf-8",
            )

            exit_code, out_text, err_text, tb_text = _run_cli(
                ["validate", "--env", str(env_path), "--schema", str(schema_path)]
            )
            self.assertEqual(tb_text, "")
            self.assertEqual(exit_code, 1)
            self.assertNotIn(port_marker, out_text + err_text)
            self.assertIn(
                "Key 'SERVICE_URL' must be a valid http/https URL", err_text
            )

    def test_main_exit_codes_and_unexpected_exception_sanitization(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_path = tmp_path / ".env"
            example_path = tmp_path / ".env.example"
            schema_path = tmp_path / ".env.schema.json"
            missing_path = tmp_path / "does_not_exist.env"

            env_path.write_text("PORT=8080\n", encoding="utf-8")
            example_path.write_text("PORT=8080\n", encoding="utf-8")
            schema_path.write_text(
                json.dumps({"PORT": {"required": True, "type": "int"}}),
                encoding="utf-8",
            )

            # Exit 0: valid validate
            code_ok, _, _, tb_ok = _run_cli(
                ["validate", "--env", str(env_path), "--schema", str(schema_path)]
            )
            self.assertEqual(tb_ok, "")
            self.assertEqual(code_ok, 0)

            # Exit 1: validation failure
            env_path.write_text("PORT=not_an_int\n", encoding="utf-8")
            code_fail, _, _, tb_fail = _run_cli(
                ["validate", "--env", str(env_path), "--schema", str(schema_path)]
            )
            self.assertEqual(tb_fail, "")
            self.assertEqual(code_fail, 1)

            # Exit 2: missing file
            with self.assertRaises(EnvGuardFileNotFoundError):
                parse_env_file(missing_path)
            code_missing, _, _, tb_missing = _run_cli(
                ["validate", "--env", str(missing_path), "--schema", str(schema_path)]
            )
            self.assertEqual(tb_missing, "")
            self.assertEqual(code_missing, 2)

            # Exit 2: unexpected ValueError must not print raw exception text or traceback
            unexpected_marker = "UNEXPECTED_INTERNAL_MARKER_808"
            with mock.patch(
                "envguard.cli.parse_env_file",
                side_effect=ValueError(f"boom {unexpected_marker}"),
            ):
                code_unexp, out_unexp, err_unexp, tb_unexp = _run_cli(
                    ["diff", "--env", str(env_path), "--example", str(example_path)]
                )
            self.assertEqual(tb_unexp, "")
            self.assertEqual(code_unexp, 2)
            self.assertIn("Error: Unexpected error occurred", err_unexp)
            self.assertNotIn(unexpected_marker, out_unexp + err_unexp)


if __name__ == "__main__":
    unittest.main()
