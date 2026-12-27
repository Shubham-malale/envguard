"""Validate the website's downloads with the actual Python CLI."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from build_starters import bundles, WORKFLOW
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
        self.assertEqual(set(self.kits), {"api", "worker", "frontend", "postgres", "nextjs", "django", "fastapi", "docker"})
        for name, kit in self.kits.items():
            with self.subTest(kit=name):
                self.assertIn(f'data-kit="{name}"', self.html)
                self.validate(kit["sample"], kit["schema"], 0)
                self.validate(kit["sample"].split("\n", 1)[1], kit["schema"], 1)
                self.validate(kit["sample"] + "\nOTHER=private-marker", kit["schema"], 1)
                self.validate(kit["sample"] + "\n" + kit["sample"], kit["schema"], 2)

    def test_starter_constraints(self):
        for name, old, bad in [("api", "8080", "70000"), ("worker", "RETRIES=0", "RETRIES=-1"),
                               ("nextjs", "production", "staging"), ("django", "false", "maybe"),
                               ("fastapi", "WORKERS=2", "WORKERS=0"), ("docker", "8080", "65536"),
                               ("frontend", "preview", "private-marker")]:
            kit = self.kits[name]
            self.validate(kit["sample"].replace(old, bad), kit["schema"], 1)

    def test_release_examples(self):
        from envguard import __version__
        for content in (self.html, (ROOT / "README.md").read_text(encoding="utf-8")):
            self.assertIn("envguard-dotenv-check==" + __version__, content)
            self.assertIn("/releases/tag/v" + __version__, content)
        self.assertIn("envguard-dotenv-check==" + __version__, __import__("build_starters").GUIDE)

    def test_postgres_port_range(self):
        kit = self.kits["postgres"]
        for port, code in [(5432, 0), (1, 0), (65535, 0), (0, 1), (65536, 1)]:
            with self.subTest(port=port):
                sample = kit["sample"].replace("PGPORT=5432", f"PGPORT={port}")
                self.validate(sample, kit["schema"], code)

    def test_api_kit_tracks_bundled_example(self):
        example = ROOT / "examples"
        self.assertEqual(self.kits["api"]["sample"], (example / "demo.env").read_text().strip())
        self.assertEqual(self.kits["api"]["schema"], json.loads((example / "schema.json").read_text()))

    def test_downloads_match_page_and_run_in_a_fresh_checkout(self):
        for path, contents in bundles():
            with self.subTest(path=path.name), tempfile.TemporaryDirectory() as temp:
                self.assertTrue(path.is_file(), "Run python build_starters.py")
                self.assertEqual(path.read_bytes(), contents, "Run python build_starters.py")
                with ZipFile(path) as archive:
                    self.assertEqual(sorted(archive.namelist()),
                                     sorted(["demo.env", "schema.json", WORKFLOW, "SETUP.md"]))
                    self.assertIsNone(archive.testzip())
                    archive.extractall(temp)
                workflow = (Path(temp) / WORKFLOW).read_text(encoding="utf-8")
                self.assertIn("pull_request:", workflow)
                self.assertIn("contents: read", workflow)
                self.assertIn("persist-credentials: false", workflow)
                self.assertNotIn("pull_request_target", workflow)
                self.assertNotIn("secrets.", workflow)
                self.assertEqual(len(re.findall(r"uses: [\w/-]+@[a-f0-9]{40}\b", workflow)), 3)
                inputs = dict(re.findall(r"^          ([\w-]+): '([^']+)'$", workflow, re.M))
                self.assertEqual(inputs["mode"], "validate")
                self.assertEqual(inputs["file"], "demo.env")
                self.assertEqual(inputs["reference"], "schema.json")
                self.assertEqual(inputs["fail-on-extra"], "true")
                fixture = Path(temp) / inputs["file"]
                original = fixture.read_bytes()
                env = {k: v for k, v in os.environ.items() if not k.startswith("EG_")}
                env.update(GITHUB_WORKSPACE=temp, EG_MODE=inputs["mode"], EG_FILE=inputs["file"],
                           EG_REFERENCE=inputs["reference"], EG_EXTRA=inputs["fail-on-extra"])
                for suffix, code in [(b"", 0), (b"EXTRA_SETTING=private-marker\n", 1),
                                     (original, 2), (b"", 0)]:
                    fixture.write_bytes(original + suffix)
                    proc = subprocess.run([sys.executable, "-I", str(ROOT / "action_runner.py")],
                                          cwd=temp, env=env, text=True, capture_output=True, timeout=20)
                    self.assertNotIn("private-marker", proc.stdout + proc.stderr)
                    self.assertEqual(proc.returncode, code)
                    self.assertEqual(json.loads(proc.stdout)["exit_code"], code)
