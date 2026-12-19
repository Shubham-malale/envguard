"""Offline end-to-end examples. Run with python test_demo.py or unittest discovery."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class DeploymentDemo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.sample = self.folder / "demo.env"
        self.schema = Path(__file__).resolve().parent / "examples" / "schema.json"

    def run_case(self, content, expected):
        self.sample.write_text(content, encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-m", "envguard", "validate", "--env", str(self.sample),
             "--schema", str(self.schema), "--strict", "--fail-on-extra", "--json"],
            cwd=self.schema.parent.parent, capture_output=True, text=True, timeout=15,
        )
        self.assertNotIn("private-marker", result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, expected)
        report = json.loads(result.stdout)
        self.assertEqual(report["exit_code"], expected)
        self.assertEqual(report["ok"], expected == 0)
        return report["errors"]

    def test_valid_deployment(self):
        good = (self.schema.parent / "demo.env").read_text(encoding="utf-8")
        self.assertEqual(self.run_case(good, 0), [])

    def test_out_of_range_port_and_unexpected_key(self):
        errors = self.run_case(
            "PORT=70000\nMODE=prod\nAPI_URL=https://example.org\nEXTRA=private-marker\n", 1)
        self.assertEqual(len(errors), 2)
        self.assertIn("PORT", errors[0])
        self.assertIn("EXTRA", errors[1])

    def test_duplicate_blocks_deployment(self):
        errors = self.run_case("PORT=8000\nPORT=private-marker\n", 2)
        self.assertIn("Duplicate key", errors[0])
        self.assertIn("line 2", errors[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
