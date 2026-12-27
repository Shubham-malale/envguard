"""End-to-end sync checks use only temporary synthetic fixtures."""
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import stat
import subprocess
import sys
import tempfile
import unittest

from envguard.cli import EnvGuardError, _append_placeholders, _sync_read


class SyncTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / ".env.example"
        self.dst = self.root / ".env"
        self.src.write_bytes(b"# private-marker\nB=private-marker\nA=one\nC=three\n")

    def invoke(self, expected, *options, as_json=True):
        cmd = [sys.executable, "-m", "envguard", "sync", "--example", str(self.src),
               "--env", str(self.dst), *options]
        proc = subprocess.run(cmd + (["--json"] if as_json else []),
                              cwd=Path(__file__).resolve().parent, text=True,
                              capture_output=True, timeout=20)
        self.assertNotIn("private-marker", proc.stdout + proc.stderr)
        self.assertNotIn(str(self.root), proc.stdout + proc.stderr)
        self.assertEqual(proc.returncode, expected, proc.stderr)
        self.assertEqual(proc.stderr, "")
        if not as_json:
            return proc.stdout
        result = json.loads(proc.stdout)
        self.assertEqual(result["command"], "sync")
        self.assertEqual(result["exit_code"], expected)
        self.assertEqual(result["ok"], expected == 0)
        return result

    def test_preview_create_and_repeat(self):
        before = self.src.read_bytes()
        self.assertEqual(self.invoke(1)["missing"], ["B", "A", "C"])
        self.assertFalse(self.dst.exists())
        applied = self.invoke(1, "--apply")
        self.assertEqual(applied["added"], ["B", "A", "C"])
        self.assertEqual(applied["empty"], applied["added"])
        self.assertEqual(applied["missing"], [])
        self.assertEqual(self.dst.read_bytes(), b"B=\nA=\nC=\n")
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(self.dst.stat().st_mode), 0o600)
        before_stat = self.dst.stat()
        self.assertEqual(self.invoke(1, "--apply")["added"], [])
        self.assertEqual(self.dst.stat().st_mtime_ns, before_stat.st_mtime_ns)
        self.assertEqual(self.src.read_bytes(), before)

    def test_preserve_bytes_endings_and_local_only_settings(self):
        for end in (b"\r\n", b"\n", b"\r"):
            with self.subTest(ending=end):
                original = b"\xef\xbb\xbf# local" + end + b'A="private-marker=x"' + end + b"EXTRA=ok"
                self.dst.write_bytes(original)
                previous_mode = self.dst.stat().st_mode
                self.assertEqual(self.invoke(1, "--apply")["added"], ["B", "C"])
                self.assertEqual(self.dst.read_bytes(), original + end + b"B=" + end + b"C=" + end)
                self.assertEqual(self.dst.stat().st_mode, previous_mode)

    def test_export_and_empty_values(self):
        self.src.write_bytes(b"export B=private-marker\nA=\nC=\n")
        self.dst.write_bytes(b"export\tA=local\nB='  '\nC=\"\"\n")
        self.invoke(2, "--apply")
        self.assertEqual(self.invoke(1, "--allow-export")["empty"], ["B", "C"])
        filled = b"export A=local\nB=false\nC=0\nEXTRA=ok\n"
        self.dst.write_bytes(filled)
        self.assertEqual(self.invoke(0, "--apply", "--allow-export")["added"], [])
        self.assertEqual(self.dst.read_bytes(), filled)

    def test_counts_and_human_guidance(self):
        self.src.write_bytes(b"PRIVATE_KEY=private-marker\n")
        data = self.invoke(1, "--counts")
        self.assertNotIn("PRIVATE_KEY", str(data))
        self.assertEqual(data["counts"], {"missing": 1, "added": 0, "empty": 0})
        preview = self.invoke(1, "--counts", as_json=False)
        self.assertIn("--apply", preview)
        self.assertNotIn("PRIVATE_KEY", preview)
        self.assertFalse(self.dst.exists())
        applied = self.invoke(1, "--apply", "--counts", as_json=False)
        self.assertIn("Fill empty", applied)
        self.assertNotIn("PRIVATE_KEY", applied)

    def test_invalid_target_is_unchanged(self):
        for raw in (b"A=1\nA=private-marker", b"private-marker", b"A=\xff",
                    b"B=bad\x00data", b'A="private-marker\nB=2'):
            self.dst.write_bytes(raw)
            self.invoke(2, "--apply")
            self.assertEqual(self.dst.read_bytes(), raw)

    def test_unusable_example_never_creates_target(self):
        for raw in (b"", b"# private-marker\n", b"export B=1\nB=private-marker"):
            self.src.write_bytes(raw)
            self.invoke(2, "--allow-export", "--apply")
            self.assertFalse(self.dst.exists())
        self.src.unlink()
        self.invoke(2, "--apply")
        self.assertFalse(self.dst.exists())

    def test_refuse_directory_and_same_file(self):
        self.dst.mkdir()
        self.invoke(2, "--apply")
        self.dst = self.src
        self.invoke(2, "--apply")

    def test_reject_shared_inode_before_reading(self):
        info = SimpleNamespace(st_mode=stat.S_IFREG, st_nlink=2)
        with patch.object(Path, "lstat", return_value=info), \
                patch.object(Path, "is_symlink", return_value=False), \
                patch.object(Path, "read_bytes") as read:
            with self.assertRaisesRegex(EnvGuardError, "hard-linked"):
                _sync_read(self.dst, "target", False, optional=True)
            read.assert_not_called()

    def test_refuse_links(self):
        other = self.root / "other"
        other.write_bytes(b"A=private-marker")
        try:
            self.dst.hardlink_to(other)
        except PermissionError:
            self.skipTest("Test filesystem does not permit hard link creation")
        self.invoke(2, "--apply")
        self.assertEqual(other.read_bytes(), b"A=private-marker")
        if os.name != "nt":
            self.dst.unlink()
            self.dst.symlink_to(other)
            self.invoke(2, "--apply")
            self.assertEqual(other.read_bytes(), b"A=private-marker")

    def test_detect_changes_between_preview_and_write(self):
        raw = b"A=first"
        self.dst.write_bytes(raw)
        info = self.dst.stat()
        self.dst.write_bytes(b"A=other")
        with self.assertRaises(EnvGuardError):
            _append_placeholders(self.dst, raw, info, ["B"])
        with self.assertRaises(FileExistsError):
            _append_placeholders(self.dst, b"", None, ["B"])
        self.assertEqual(self.dst.read_bytes(), b"A=other")

    def test_abbreviated_write_option_is_rejected(self):
        cmd = [sys.executable, "-m", "envguard", "sync", "--example", str(self.src),
               "--env", str(self.dst), "--app"]
        proc = subprocess.run(cmd, cwd=Path(__file__).resolve().parent,
                              capture_output=True, timeout=20)
        self.assertEqual(proc.returncode, 2)
        self.assertFalse(self.dst.exists())
