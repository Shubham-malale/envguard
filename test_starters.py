"""Validate the website's downloads with the actual Python CLI."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import tempfile
import unittest

from envguard.cli import main


ROOT = Path(__file__).resolve().parent


class StarterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "docs/index.html").read_text(encoding="utf-8")
        cls.kits = json.loads(re.search(
            r'<script id="presets" type="application/json">(.*?)</script>', cls.html, re.S
        ).group(1))

    def validate(self, data, rules, expected):
        with tempfile.TemporaryDirectory() as temp:
            fixture = Path(temp) / "demo.env"
            schema = Path(temp) / "schema.json"
            fixture.write_text(data + "\n", encoding="utf-8")
            schema.write_text(json.dumps(rules), encoding="utf-8")
            with redirect_stdout(StringIO()) as stream:
                code = main(["validate", "--schema", str(schema), "--env", str(fixture),
                             "--strict", "--fail-on-extra", "--json"])
            self.assertEqual(code, expected)
            self.assertEqual(json.loads(stream.getvalue())["exit_code"], code)
            self.assertNotIn("private-marker", stream.getvalue())

    def test_all_downloads_and_missing_keys(self):
        self.assertEqual(set(self.kits), {"api", "worker", "frontend"})
        for name, kit in self.kits.items():
            with self.subTest(kit=name):
                self.assertIn(f'data-kit="{name}"', self.html)
                self.validate(kit["sample"], kit["schema"], 0)
                self.validate(kit["sample"].split("\n", 1)[1], kit["schema"], 1)
                self.validate(kit["sample"] + "\nOTHER=private-marker", kit["schema"], 1)
                self.validate(kit["sample"] + "\n" + kit["sample"], kit["schema"], 2)

    def test_starter_constraints(self):
        for name, old, bad in [("api", "8080", "70000"), ("worker", "RETRIES=0", "RETRIES=-1"),
                               ("frontend", "preview", "private-marker")]:
            kit = self.kits[name]
            self.validate(kit["sample"].replace(old, bad), kit["schema"], 1)

    def test_api_kit_tracks_bundled_example(self):
        example = ROOT / "examples"
        self.assertEqual(self.kits["api"]["sample"], (example / "demo.env").read_text().strip())
        self.assertEqual(self.kits["api"]["schema"], json.loads((example / "schema.json").read_text()))
