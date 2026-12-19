import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

from envguard.cli import main, validate_against_schema, EnvGuardError


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.env = Path(tmp.name) / "sample"
        self.schema = self.env.with_suffix(".json")
        self.env.write_text("PORT=99999\nMODE=private_marker\n")
        self.schema.write_text('{"PORT":{"type":"int","max":65535},"MODE":{"enum":["dev"]}}')

    def check(self, code, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            result = main([*map(str, args), "--json"])
        self.assertEqual(result, code)
        self.assertEqual(err.getvalue(), "")
        self.assertNotIn("private_marker", out.getvalue())
        data = json.loads(out.getvalue())
        self.assertEqual(data["exit_code"], code)
        self.assertEqual(data["ok"], code == 0)
        return data

    def validate(self, code, *opts):
        return self.check(code, "validate", "--env", self.env, "--schema", self.schema, *opts)

    def test_multiple_errors(self):
        self.assertEqual(len(self.validate(1)["errors"]), 2)

    def test_boundary(self):
        self.env.write_text("PORT=65535\nMODE=dev")
        self.validate(0)

    def test_lower_bound(self):
        self.assertTrue(validate_against_schema({"A": "0"}, {"A": {"type": "int", "min": 1}}))

    def test_invalid_rules(self):
        for rule in [{"enum": []}, {"min": 1}, {"type": "int", "max": True},
                     {"type": "int", "min": 3, "max": 2}, {"enum": [False]}]:
            with self.subTest(rule=rule), self.assertRaises(EnvGuardError):
                validate_against_schema({}, {"A": rule})

    def test_duplicate_json(self):
        for text in ['{"A":{},"A":{}}', '{"A":{"required":true,"required":false}}']:
            self.schema.write_text(text)
            self.validate(2)

    def test_extra(self):
        self.schema.write_text("{}")
        self.validate(0)
        self.validate(1, "--fail-on-extra")

    def test_diff(self):
        self.schema.write_text("MODE=")
        args = ("diff", "--env", self.env, "--example", self.schema)
        self.assertEqual(self.check(0, *args)["extra"], ["PORT"])
        self.check(1, *args, "--fail-on-extra")

    def test_self_overwrite(self):
        before = self.env.read_bytes()
        self.check(2, "init", "--example", self.env, "--output", self.env, "--force")
        self.assertEqual(before, self.env.read_bytes())

    def test_invalid_key(self):
        self.env.write_text("bad private_marker=value")
        self.validate(2)

    def test_init(self):
        data = self.check(0, "init", "--example", self.env, "--output", self.schema, "--force")
        self.assertEqual(data["key_count"], 2)
        self.assertNotIn("private_marker", self.schema.read_text())
        self.validate(0)

    def test_bad_url(self):
        for value in ["https://a b", "https://example.org:"]:
            self.assertTrue(validate_against_schema({"A": value}, {"A": {"type": "url"}}))

    def test_infer_is_opt_in(self):
        args = ("init", "--example", self.env, "--output", self.schema, "--force")
        self.check(0, *args)
        self.assertEqual(json.loads(self.schema.read_text())["PORT"]["type"], "string")
        self.check(0, *args, "--infer")
        self.assertEqual(json.loads(self.schema.read_text())["PORT"]["type"], "int")
        self.assertNotIn("private_marker", self.schema.read_text())

    def test_conservative_inference(self):
        from envguard.cli import infer_type
        for value in ["", "0", "1", "000123", "9" * 20, "http://", "3.14", "a=b"]:
            self.assertEqual(infer_type(value), "string")
        self.assertEqual(infer_type("TRUE"), "bool")
        self.assertEqual(infer_type("-42"), "int")
        self.assertEqual(infer_type("https://example.org"), "url")

    def test_inferred_schema_round_trip(self):
        self.env.write_text("MODE=test\nDEBUG=false\nURL=https://example.org\nPORT=8000")
        self.check(0, "init", "--example", self.env, "--output", self.schema, "--force", "--infer")
        self.validate(0, "--strict", "--fail-on-extra")
