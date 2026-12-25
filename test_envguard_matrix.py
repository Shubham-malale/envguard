import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from envguard_matrix import check


class MatrixTests(unittest.TestCase):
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
