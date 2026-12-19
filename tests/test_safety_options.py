import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from envguard.cli import EnvGuardValueError, main, parse_env_file

class SafetyOptionsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.example = self.root / "example"
        self.example.write_text("A=first\nA=second\n", encoding="utf-8")

    def run_cli(self, *args):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_duplicate_default_and_strict(self):
        self.assertEqual(parse_env_file(self.example), {"A": "second"})
        with self.assertRaises(EnvGuardValueError) as caught:
            parse_env_file(self.example, strict=True)
        self.assertIn("line 2", str(caught.exception))
        self.assertNotIn("second", str(caught.exception))

    def test_init_no_clobber_and_force(self):
        output = self.root / "schema.json"
        args = ("init", "--example", str(self.example), "--output", str(output))
        self.assertEqual(self.run_cli(*args)[0], 0)
        output.write_text("keep", encoding="utf-8")
        code, _, err = self.run_cli(*args)
        self.assertEqual(code, 2)
        self.assertIn("--force", err)
        self.assertEqual(output.read_text(encoding="utf-8"), "keep")
        self.assertEqual(self.run_cli(*args, "--force")[0], 0)
        self.assertIn("A", json.loads(output.read_text(encoding="utf-8")))

    def test_strict_cli_paths(self):
        output = self.root / "strict.json"
        schema = self.root / "schema.json"
        schema.write_text('{"A":{"required":true,"type":"string"}}', encoding="utf-8")
        clean = self.root / "clean"
        clean.write_text("A=ok\n", encoding="utf-8")
        commands = []
        commands.append(("init", "--example", str(self.example), "--output", str(output), "--strict"))
        commands.append(("validate", "--env", str(self.example), "--schema", str(schema), "--strict"))
        commands.append(("diff", "--env", str(clean), "--example", str(self.example), "--strict"))
        commands.append(("diff", "--env", str(self.example), "--example", str(clean), "--strict"))
        for args in commands:
            code, _, err = self.run_cli(*args)
            self.assertEqual(code, 2, args)
            self.assertIn("Duplicate key", err)
            self.assertNotIn("second", err)
        self.assertFalse(output.exists())
        