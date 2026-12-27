import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ActionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "sample workspace"
        self.root.mkdir()
        (self.root / ".env").write_text("PORT=8080\n", encoding="utf-8")
        (self.root / ".env.schema.json").write_text('{"PORT":{"type":"int"}}', encoding="utf-8")
        (self.root / ".env.example").write_text("PORT=\n", encoding="utf-8")

    def check(self, code, **options):
        env = {k: v for k, v in os.environ.items() if not k.startswith("EG_")}
        env.update(GITHUB_WORKSPACE=str(self.root), **options)
        result = subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("action_runner.py").resolve())],
                                env=env, cwd=self.root, capture_output=True, text=True, timeout=15)
        self.assertNotIn("private-marker", result.stdout + result.stderr)
        self.assertEqual(result.returncode, code, result.stderr)
        if result.stdout:
            self.assertEqual(json.loads(result.stdout)["exit_code"], code)

    def test_defaults_and_diff(self):
        self.check(0)
        self.check(0, EG_MODE="diff")

    def test_extra_is_explicit(self):
        (self.root / "my sample.env").write_text("PORT=2\nOTHER=private-marker")
        self.check(1, EG_FILE="my sample.env")
        self.check(0, EG_FILE="my sample.env", EG_EXTRA="false")

    def test_strict_duplicates(self):
        (self.root / ".env").write_text("PORT=2\nPORT=private-marker")
        self.check(2)

    def test_reject_bad_settings(self):
        self.check(2, EG_MODE="init")
        self.check(2, EG_EXTRA="maybe")
        self.check(2, EG_ALLOW_EXPORT="private-marker")

    def test_export_requires_opt_in_in_both_modes(self):
        (self.root / ".env").write_text("export\tPORT=8080\n")
        (self.root / ".env.example").write_text("export PORT=private-marker\n")
        for mode in ("validate", "diff"):
            with self.subTest(mode=mode):
                self.check(2, EG_MODE=mode)
                self.check(0, EG_MODE=mode, EG_ALLOW_EXPORT="True")

    def test_export_preserves_duplicate_type_and_extra_checks(self):
        for body, code in [("export PORT=1\nPORT=private-marker", 2),
                           ("export PORT=private-marker", 1),
                           ("PORT=1\nexport EXTRA=private-marker", 1)]:
            (self.root / ".env").write_text(body)
            self.check(code, EG_ALLOW_EXPORT="true")

    def test_paths_cannot_escape(self):
        (self.root.parent / "outside").write_text("PORT=2")
        self.check(2, EG_FILE="../outside")
        self.check(2, EG_REFERENCE=str(self.root / ".env.schema.json"))
