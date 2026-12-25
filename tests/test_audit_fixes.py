import os
import stat
import tempfile
import unittest
from pathlib import Path

from envguard.cli import main, validate_type


class AuditFixTests(unittest.TestCase):
    def test_int_requires_ascii_digits_without_underscores(self):
        for valid in ("0", "42", "-42", "+7"):
            self.assertIsNone(validate_type("PORT", valid, "int"), valid)
        for invalid in ("1_000", "\u0967\u0968\u0969", "\u0661\u0662\u0663", "1.0", "1e2"):
            self.assertEqual(
                validate_type("PORT", invalid, "int"),
                "Key 'PORT' must be an integer",
                invalid,
            )

    @unittest.skipIf(os.name == "nt", "POSIX mode bits")
    def test_init_force_preserves_readable_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            example = root / "example.env"
            schema = root / "schema.json"
            example.write_text("PORT=8080\n", encoding="utf-8")
            self.assertEqual(main(["init", "--example", str(example), "--output", str(schema), "--force"]), 0)
            mode = stat.S_IMODE(schema.stat().st_mode)
            self.assertEqual(mode & 0o444, 0o444)

            os.chmod(schema, 0o640)
            self.assertEqual(main(["init", "--example", str(example), "--output", str(schema), "--force"]), 0)
            self.assertEqual(stat.S_IMODE(schema.stat().st_mode), 0o640)


if __name__ == "__main__":
    unittest.main()
