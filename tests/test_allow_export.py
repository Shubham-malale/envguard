import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from envguard.cli import EnvGuardValueError, main, parse_env_file


class AllowExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_rejected_by_default(self):
        env = self.root / "shell.env"
        env.write_text("export PORT=8080\n", encoding="utf-8")
        with self.assertRaises(EnvGuardValueError) as ctx:
            parse_env_file(env)
        self.assertNotIn("8080", str(ctx.exception))
        self.assertNotIn("PORT", str(ctx.exception))

    def test_valid_export_lines_and_normal_export_keys(self):
        env = self.root / "shell.env"
        env.write_text(
            "\n".join(
                [
                    "export PORT=8080",
                    'export   MODE = "prod"',
                    "export\tDEBUG=true",
                    "export_mode=keep",
                    "export=1",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        parsed = parse_env_file(env, strict=True, allow_export=True)
        self.assertEqual(
            parsed,
            {
                "PORT": "8080",
                "MODE": "prod",
                "DEBUG": "true",
                "export_mode": "keep",
                "export": "1",
            },
        )

    def test_malformed_export_never_leaks_marker(self):
        marker = "SYNTHETIC_EXPORT_SECRET_987"
        for line in (
            f"export ={marker}",
            f"export {marker}",
            f"export export PORT={marker}",
            f"EXPORT PORT={marker}",
            "export",
        ):
            env = self.root / "bad.env"
            env.write_text(line + "\n", encoding="utf-8")
            with self.subTest(line=line):
                with self.assertRaises(EnvGuardValueError) as ctx:
                    parse_env_file(env, allow_export=True)
                self.assertNotIn(marker, str(ctx.exception))

    def test_duplicate_detected_with_strict_and_allow_export(self):
        env = self.root / "dup.env"
        env.write_text("export PORT=8080\nPORT=9000\n", encoding="utf-8")
        with self.assertRaises(EnvGuardValueError) as ctx:
            parse_env_file(env, strict=True, allow_export=True)
        self.assertIn("Duplicate key", str(ctx.exception))
        self.assertNotIn("9000", str(ctx.exception))

    def test_cli_init_validate_and_diff_with_allow_export(self):
        example = self.root / "contract.env"
        env = self.root / "app.env"
        schema = self.root / "schema.json"
        example.write_text("export PORT=8080\nexport MODE=dev\n", encoding="utf-8")
        env.write_text("export PORT=9000\nMODE=prod\n", encoding="utf-8")

        # Default rejects export prefix
        code, _, _ = self.run_cli("init", "--example", str(example), "--output", str(schema))
        self.assertEqual(code, 2)
        self.assertFalse(schema.exists())

        # Opt-in succeeds for init, validate, and diff
        code, out, _ = self.run_cli(
            "init", "--example", str(example), "--output", str(schema),
            "--infer", "--strict", "--allow-export", "--json",
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["key_count"], 2)

        code, out, _ = self.run_cli(
            "validate", "--env", str(env), "--schema", str(schema),
            "--strict", "--fail-on-extra", "--allow-export", "--json",
        )
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["ok"])

        code, out, _ = self.run_cli(
            "diff", "--env", str(env), "--example", str(example),
            "--strict", "--fail-on-extra", "--allow-export", "--json",
        )
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["ok"])


if __name__ == "__main__":
    unittest.main()
