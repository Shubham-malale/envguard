import contextlib
import io
import json
import tempfile
import traceback
import unittest
from pathlib import Path

from envguard.cli import (
    diff_env_files,
    main,
    parse_env_file,
    validate_against_schema,
    validate_type,
)


class TestEnvGuard(unittest.TestCase):
    def test_parse_env_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_path = Path(tmp) / ".env"
            env_path.write_text(
                '# comment\nPORT=8080\nAPP_URL="https://example.com"\n',
                encoding="utf-8",
            )
            parsed = parse_env_file(env_path)
            self.assertEqual(parsed, {"PORT": "8080", "APP_URL": "https://example.com"})

    def test_validate_against_schema_success(self) -> None:
        env_data = {
            "PORT": "3000",
            "DEBUG": "true",
            "API_URL": "https://api.example.com",
        }
        schema = {
            "PORT": {"required": True, "type": "int"},
            "DEBUG": {"required": True, "type": "bool"},
            "API_URL": {"required": True, "type": "url"},
        }
        self.assertEqual(validate_against_schema(env_data, schema), [])

    def test_validate_against_schema_errors(self) -> None:
        env_data = {"PORT": "dummy-not-an-int"}
        schema = {
            "PORT": {"required": True, "type": "int"},
            "DUMMY_TOKEN": {"required": True, "type": "string"},
        }
        errors = validate_against_schema(env_data, schema)
        self.assertEqual(len(errors), 2)
        self.assertIn("Key 'PORT' must be an integer", errors)
        self.assertIn("Missing required key: 'DUMMY_TOKEN'", errors)

    def test_validate_type_does_not_leak_raw_values(self) -> None:
        dummy_values = {
            "int": "DUMMY_INT_VAL_12345",
            "bool": "DUMMY_BOOL_VAL_67890",
            "url": "DUMMY_URL_VAL_ABCDE",
        }
        for expected_type, dummy_val in dummy_values.items():
            err = validate_type("SAMPLE_KEY", dummy_val, expected_type)
            self.assertIsNotNone(err)
            assert err is not None
            self.assertNotIn(dummy_val, err)
            self.assertIn("SAMPLE_KEY", err)

    def test_cli_validate_logs_do_not_leak_values_or_source_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_path = tmp_path / ".env"
            schema_path = tmp_path / ".env.schema.json"

            fake_int = "FAKE_INT_VALUE_DO_NOT_LOG"
            fake_bool = "FAKE_BOOL_VALUE_DO_NOT_LOG"
            fake_url = "FAKE_URL_VALUE_DO_NOT_LOG"
            raw_lines = [
                f"PORT={fake_int}",
                f"DEBUG={fake_bool}",
                f"ENDPOINT={fake_url}",
            ]
            env_path.write_text("\n".join(raw_lines) + "\n", encoding="utf-8")
            schema_path.write_text(
                json.dumps(
                    {
                        "PORT": {"required": True, "type": "int"},
                        "DEBUG": {"required": True, "type": "bool"},
                        "ENDPOINT": {"required": True, "type": "url"},
                    }
                ),
                encoding="utf-8",
            )

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with (
                contextlib.redirect_stdout(stdout_buf),
                contextlib.redirect_stderr(stderr_buf),
            ):
                exit_code = main(
                    ["validate", "--env", str(env_path), "--schema", str(schema_path)]
                )

            combined_logs = stdout_buf.getvalue() + stderr_buf.getvalue()
            self.assertEqual(exit_code, 1)
            for dummy_val in (fake_int, fake_bool, fake_url):
                self.assertNotIn(dummy_val, combined_logs)
            for line in raw_lines:
                self.assertNotIn(line, combined_logs)

    def test_parse_errors_do_not_leak_source_lines_or_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            bad_syntax_line = "BROKEN_LINE_DUMMY_VALUE_999"
            bad_syntax_file = tmp_path / ".env.bad"
            bad_syntax_file.write_text(bad_syntax_line + "\n", encoding="utf-8")

            stderr_buf = io.StringIO()
            with contextlib.redirect_stderr(stderr_buf):
                exit_code = main(
                    [
                        "diff",
                        "--env",
                        str(bad_syntax_file),
                        "--example",
                        str(bad_syntax_file),
                    ]
                )
            self.assertEqual(exit_code, 2)
            self.assertNotIn(bad_syntax_line, stderr_buf.getvalue())

            empty_key_value = "DUMMY_ORPHAN_VALUE_888"
            empty_key_line = f"={empty_key_value}"
            empty_key_file = tmp_path / ".env.emptykey"
            empty_key_file.write_text(empty_key_line + "\n", encoding="utf-8")

            stderr_buf2 = io.StringIO()
            with contextlib.redirect_stderr(stderr_buf2):
                exit_code2 = main(
                    [
                        "diff",
                        "--env",
                        str(empty_key_file),
                        "--example",
                        str(empty_key_file),
                    ]
                )
            self.assertEqual(exit_code2, 2)
            self.assertNotIn(empty_key_value, stderr_buf2.getvalue())
            self.assertNotIn(empty_key_line, stderr_buf2.getvalue())

    def test_malformed_bracketed_url_does_not_leak_marker(self) -> None:
        marker = "FAKE_BRACKET_MARKER_98765"
        malformed_url = f"https://[{marker}/path"

        err = validate_type("ENDPOINT", malformed_url, "url")
        self.assertEqual(err, "Key 'ENDPOINT' must be a valid http/https URL")
        assert err is not None
        self.assertNotIn(marker, err)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_path = tmp_path / ".env"
            schema_path = tmp_path / ".env.schema.json"

            env_path.write_text(f"ENDPOINT={malformed_url}\n", encoding="utf-8")
            schema_path.write_text(
                json.dumps({"ENDPOINT": {"required": True, "type": "url"}}),
                encoding="utf-8",
            )

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            tb_text = ""
            exit_code = None
            try:
                with (
                    contextlib.redirect_stdout(stdout_buf),
                    contextlib.redirect_stderr(stderr_buf),
                ):
                    exit_code = main(
                        [
                            "validate",
                            "--env",
                            str(env_path),
                            "--schema",
                            str(schema_path),
                        ]
                    )
            except BaseException:
                tb_text = traceback.format_exc()

            stdout_text = stdout_buf.getvalue()
            stderr_text = stderr_buf.getvalue()

            self.assertEqual(tb_text, "")
            self.assertEqual(exit_code, 1)
            self.assertNotIn(marker, stdout_text)
            self.assertNotIn(marker, stderr_text)
            self.assertNotIn(marker, tb_text)
            self.assertIn("Key 'ENDPOINT' must be a valid http/https URL", stderr_text)

    def test_diff_env_files(self) -> None:
        missing, extra = diff_env_files({"A": "1", "C": "3"}, {"A": "1", "B": "2"})
        self.assertEqual(missing, ["B"])
        self.assertEqual(extra, ["C"])

    def test_cli_init_and_validate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            example = tmp_path / ".env.example"
            env = tmp_path / ".env"
            schema = tmp_path / ".env.schema.json"

            example.write_text("PORT=8000\n", encoding="utf-8")
            env.write_text("PORT=9000\n", encoding="utf-8")

            self.assertEqual(
                main(["init", "--example", str(example), "--output", str(schema)]), 0
            )
            self.assertTrue(
                json.loads(schema.read_text(encoding="utf-8"))["PORT"]["required"]
            )
            self.assertEqual(
                main(["validate", "--env", str(env), "--schema", str(schema)]), 0
            )


if __name__ == "__main__":
    unittest.main()
