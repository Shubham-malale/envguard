import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from envguard_matrix import check


class MatrixTests(unittest.TestCase):
    def test_order_and_isolation(self):
        import subprocess
        from unittest.mock import patch
        def fake(args,**kwargs):
            if args[-1].endswith("slow"):
                raise subprocess.TimeoutExpired(args,1)
            payload='{"command":"diff","exit_code":0,"ok":true}'
            if args[-1].endswith("bad"):
                payload='{"command":"diff","exit_code":0,"ok":false}'
            return subprocess.CompletedProcess(args,0,payload)
        with patch("envguard_matrix.subprocess.run",side_effect=fake):
            rows=check("ref",["slow","good","bad"],jobs=3,timeout=1)
        self.assertEqual([r["input"] for r in rows],[1,2,3])
        self.assertEqual([r["exit"] for r in rows],[2,0,2])
        self.assertEqual(rows[0]["result"],"timeout")

    def test_bounds(self):
        self.assertRaises(ValueError,check,"ref",["x"],jobs=9)
        self.assertRaises(ValueError,check,"ref",["x"],timeout=0)

    def test_codes_and_privacy(self):
        with TemporaryDirectory() as td:
            fixtures=[]
            for i,body in enumerate(["PORT=1","MODE=private-marker","PORT=1\\nPORT=2".replace("\\n","\n")]):
                path=Path(td)/str(i)
                path.write_text(body)
                fixtures.append(path)
            report=check(fixtures[0],fixtures)
            self.assertEqual([r["exit"] for r in report],[0,1,2])
            self.assertNotIn("private-marker",str(report))

    def test_schema(self):
        with TemporaryDirectory() as td:
            schema=Path(td)/"schema.json"
            schema.write_text('{"PORT":{"required":true,"type":"int"}}')
            fixture=Path(td)/"example.env"
            fixture.write_text("PORT=1234")
            self.assertEqual(check(schema,[fixture],True)[0]["exit"],0)

    def test_counts_from_another_directory(self):
        import json
        import subprocess
        import sys
        script = Path(__file__).resolve().with_name("envguard_matrix.py")
        with TemporaryDirectory() as td:
            root = Path(td)
            (root / "contract").write_text("export PRIVATE_KEY=\nB=\n")
            (root / "ok").write_text("PRIVATE_KEY=1\nexport B=2\n")
            (root / "private-path").write_text("export C=private-marker\n")
            (root / "bad").write_text("export B=1\nB=private-marker\n")
            args = [sys.executable, str(script), "--example", "contract", "--counts",
                    "--allow-export", "--jobs", "2", "ok", "private-path", "bad"]
            for json_mode in (False, True):
                result = subprocess.run(args + (["--json"] if json_mode else []), cwd=root,
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stderr, "")
                self.assertNotIn("private", result.stdout.lower())
                if json_mode:
                    rows = json.loads(result.stdout)
                    self.assertEqual([row["exit"] for row in rows], [0, 1, 2])
                    self.assertEqual(rows[0]["counts"], {"missing": 0, "extra": 0})
                    self.assertEqual(rows[1]["counts"], {"missing": 2, "extra": 1})
                    self.assertNotIn("counts", rows[2])
                else:
                    self.assertIn("Input 2: mismatch (missing=2, extra=1)", result.stdout)

    def test_schema_counts_and_legacy_format(self):
        with TemporaryDirectory() as td:
            schema = Path(td) / "contract"
            schema.write_text('{"PORT":{"type":"int"},"MODE":{"required":true}}')
            fixture = Path(td) / "fixture"
            fixture.write_text("export PORT=private-marker\n")
            self.assertEqual(check(schema, [fixture], True)[0]["exit"], 2)
            legacy = check(schema, [fixture], True, allow_export=True)
            self.assertEqual(legacy, [{"input": 1, "exit": 1, "result": "mismatch"}])
            detailed = check(schema, [fixture], True, allow_export=True, counts=True)
            self.assertEqual(detailed[0]["counts"], {"errors": 2})

    def test_counts_reject_inconsistent_or_incomplete_reports(self):
        import json
        import subprocess
        from unittest.mock import patch
        for fields in [{}, {"extra": "private-marker", "missing": []},
                       {"extra": ["private-marker"], "missing": []}]:
            payload = json.dumps(dict(command="diff", ok=True, exit_code=0, **fields))
            with patch("envguard_matrix.subprocess.run",
                       return_value=subprocess.CompletedProcess([], 0, payload)):
                self.assertEqual(check("ref", ["x"], counts=True),
                                 [{"input": 1, "exit": 2, "result": "input or CLI error"}])

    def test_readme_walkthrough(self):
        root = Path(__file__).resolve().parent
        fixtures = [root / "examples/demo.env", root / "staging.env.example"]
        for schema, reference, expected in [
            (True, root / "examples/schema.json", {"errors": 2}),
            (False, fixtures[0], {"missing": 2, "extra": 0}),
        ]:
            rows = check(reference, fixtures, schema, jobs=2, allow_export=True, counts=True)
            self.assertEqual([row["exit"] for row in rows], [0, 1])
            self.assertEqual(rows[1]["counts"], expected)
        with TemporaryDirectory() as td:
            fixed = Path(td) / "fixed"
            body = fixtures[1].read_text(encoding="utf-8").replace("70000", "8080")
            fixed.write_text(body + "\nAPI_URL=https://example.org\n", encoding="utf-8")
            rows = check(root / "examples/schema.json", [fixed], True, allow_export=True)
            self.assertEqual(rows[0]["exit"], 0)
