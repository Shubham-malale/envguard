import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from envguard_matrix import check


class MatrixTests(unittest.TestCase):
    def test_order_and_isolation(self):
        import subprocess
        from unittest.mock import patch
        def fake(args,**kwargs):
            if "--env=slow" in args:
                raise subprocess.TimeoutExpired(args,1)
            payload='{"command":"diff","exit_code":0,"ok":true}'
            if "--env=bad" in args:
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
