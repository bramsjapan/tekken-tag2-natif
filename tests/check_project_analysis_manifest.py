"""Synthetic reports only. Run via unittest discovery from the repository root."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from check_group import inputs
from compile_group import MAX_MANIFEST, compile_group, plan_closure, read_bytes
from tools import project_analysis_manifest as projection


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name) / "report.json"
        self.dst = self.src.with_name("small.json")
        self.raw, self.m = inputs()

    def write(self, obj):
        self.src.write_bytes(json.dumps(obj, ensure_ascii=False).encode())

    def test_cli_same_closure_and_compilation(self):
        self.m["functions"].append(dict(start="0xAB00", end="0xAB04",
                                        callees=["0xAB00"] * 33))
        expected = copy.deepcopy(self.m)
        self.m["target"]["name"] = "unused"
        self.m["functions"][0]["blocks"] = [{"callees": [False]}]
        self.write({"functions": self.m["functions"], "ignored": self.m,
                    "target": self.m["target"]})
        subprocess.run([sys.executable, "-B", projection.__file__, self.src, self.dst],
                       cwd=self.src.parent, check=True)
        result = json.loads(read_bytes(self.dst, MAX_MANIFEST))
        self.assertEqual(result, expected)
        self.assertEqual(result["target"]["sha256"], self.m["target"]["sha256"])
        for entry in (None, 0x1040):
            self.assertEqual(plan_closure(result, entry), plan_closure(self.m, entry))
        self.assertEqual(compile_group(self.raw, self.m), compile_group(self.raw, result))

    def test_missing_callee_preserved_for_compiler(self):
        self.m["functions"].pop()
        self.write(self.m)
        projection.project(self.src, self.dst)
        result = json.loads(self.dst.read_bytes())
        self.assertEqual(result, self.m)
        for manifest in (self.m, result):
            with self.assertRaisesRegex(ValueError, "missing callee 0x00001040"):
                plan_closure(manifest)

    def test_failed_cli_keeps_destination(self):
        self.write(self.m)
        with self.src.open("ab") as stream:
            stream.write(b" " * 100000 + b"!")
        self.dst.write_bytes(b"keep")
        run = subprocess.run([sys.executable, "-B", projection.__file__, self.src, self.dst],
                             capture_output=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn(b"trailing", run.stderr)
        self.assertEqual(self.dst.read_bytes(), b"keep")

    def test_stream_boundaries_and_ignored_metadata(self):
        extra = ['é"\\\n{}[]' * 8000, None, False, True, -2.31e-65, {"x": []}]
        self.src.write_bytes(json.dumps(dict(self.m, extra=extra)).encode())
        with patch.object(projection, "CHUNK", 13):
            projection.project(self.src, self.dst)
        self.assertEqual(json.loads(self.dst.read_bytes()), self.m)

    def test_no_partial_output(self):
        good = json.dumps(self.m).encode()
        bad = [good[:-1], good + b"{}", good + b"\xff", b"[]",
               good[:-1] + b',"functions":[]}', good.replace(b'"target"', b'"other"')]
        for tail in (b'[0,]', b'{"a":1,}', b'NaN', b'01', b'1e+', b'"\\q"', b'"\\u123"'):
            bad.append(good[:-1] + b',"late":' + tail + b'}')
        for data in bad:
            with self.subTest(tail=data[-20:]):
                self.src.write_bytes(data)
                with self.assertRaises(ValueError):
                    projection.project(self.src, self.dst)
                self.assertFalse(self.dst.exists())
                self.assertEqual(list(self.src.parent.iterdir()), [self.src])

    def test_schema_and_existing_destination(self):
        self.dst.write_bytes(b"keep")
        row = self.m["functions"][0]
        for field, value in (("start", "0x1020"), ("start", "0x1201"),
                             ("end", "0x0"), ("end", 12), ("callees", None),
                             ("callees", [False]), ("callees", ["0x100000000"])):
            self.write(dict(self.m, functions=self.m["functions"] + [{
                **row, "start": "0x1200", "end": "0x1240", field: value}]))
            self.reject()
        for change in ({"target": None}, {"functions": {}}, {"functions": [None]},
                       {"functions": [{}]}, {"functions": []}):
            self.write(dict(self.m, **change))
            self.reject()
        for change in ({"sha256": "f" * 63}, {"sha256": "z" * 64},
                       {"entry_point": "1020"}, {"entry_point": "0x1"}):
            self.write(dict(self.m, target=dict(self.m["target"], **change)))
            self.reject()

    def reject(self):
        with self.assertRaises(ValueError):
            projection.project(self.src, self.dst)
        self.assertEqual(self.dst.read_bytes(), b"keep")

    def test_size_limit_and_input_protection(self):
        self.write(self.m)
        original = self.src.read_bytes()
        with self.assertRaises(ValueError):
            projection.project(self.src, self.src)
        self.assertEqual(self.src.read_bytes(), original)
        projection.project(self.src, self.dst)
        size = self.dst.stat().st_size
        with patch.object(projection, "MAX_MANIFEST", size):
            projection.project(self.src, self.dst)
        self.dst.write_bytes(b"keep")
        with patch.object(projection, "MAX_MANIFEST", size - 1):
            self.reject()


if __name__ == "__main__":
    unittest.main()
