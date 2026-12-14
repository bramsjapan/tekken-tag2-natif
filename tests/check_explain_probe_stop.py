"""A-09: synthetic RPX images and A-08 events only."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from check_rpx import build
from check_import_sites import fixture
from tools import explain_probe_stop as tool


def event(pc=0x1000, category="explicit_stop", status=1):
    return dict(pc=pc, category=category, status=status)


class ExplainProbeStop(unittest.TestCase):
    def test_local_after_rel24(self):
        # The unpatched instruction is bl +0.
        result = tool.explain_probe_stop(build(), event("0x1000"))
        self.assertEqual(result["pc"], "0x00001000")
        self.assertEqual(result["scope"], "static_only")
        self.assertEqual(result["target"], dict(kind="local", address="0x0000101c",
                                                evidence="REL24"))
        self.assertNotIn("uncertainty", result)

    def test_backward_addend_and_noncall_relocation(self):
        raw = build(chain=True)
        old = struct.pack(">IIi", 0x1024, 0x60a, 0)
        self.assertEqual(raw.count(old), 1)
        for info, addend in [(0x10a, -4), (0x101, 0x4bfffff5 - 0x101c)]:
            data = raw.replace(old, struct.pack(">IIi", 0x1024, info, addend))
            result = tool.explain_probe_stop(data, event(0x1024))
            if info == 0x10a:
                self.assertEqual(result["target"]["address"], "0x00001018")
            else:
                self.assertNotIn("target", result)

    def test_named_import_hook_site(self):
        for status in (-8, 1, -77):
            result = tool.explain_probe_stop(fixture(), event(0x1000, "hook_failure", status))
            self.assertEqual(result["target"], dict(kind="import", module="fixture",
                                                    symbol="First"))
            self.assertEqual(result["status"], status)
            self.assertEqual(result["pc"], "0x00001000")
            self.assertIn("site d’appel, cause interne non établie", result["reason"])

    def test_no_direct_call(self):
        for pc in (0x1004, 0x1008):
            result = tool.explain_probe_stop(fixture(), event(pc, "uncovered_path", -8))
            self.assertEqual(result["category"], "uncovered_path")
            self.assertEqual(result["uncertainty"], "no_direct_bl")
            self.assertNotIn("target", result)
        indirect = tool.explain_probe_stop(fixture(branch=0x4e800421),
                                           event(0x1000, "hook_failure", 3))
        self.assertNotIn("target", indirect)
        self.assertIn("site d’appel, cause interne non établie", indirect["reason"])

    def test_no_fallback_to_placeholder(self):
        for raw, pc, why in [
                (build(), 0x1010, "unresolved_relocation"),
                (build(extra_reloc=(0x1000, 2, 10)), 0x1000, "ambiguous_relocation"),
                (fixture(bad_link=True), 0x1000, "invalid_import")]:
            with self.subTest(why=why):
                result = tool.explain_probe_stop(raw, event(pc))
                self.assertNotIn("target", result)
                self.assertEqual(result["uncertainty"], why)

    def test_malformed_event_or_image(self):
        for bad in [None, [], {}, dict(event(), extra=0), event(True), event(0x1002),
                    event("1000"), event(1 << 32), event(-4), event(category=[]),
                    event(category="unknown"), event(status=True), event(status=1.0),
                    event(status=-8), event(category="uncovered_path"),
                    event(category="hook_failure", status=0),
                    event(category="hook_failure", status=1 << 31), event(0x2008)]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                tool.explain_probe_stop(fixture(), bad)
        with self.assertRaises(ValueError):
            tool.explain_probe_stop(build(symbol_overflow=True), event())

    def test_cli_json_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            image, diagnostic = root / "test.rpx", root / "event.json"
            image.write_bytes(build())

            def run(payload):
                diagnostic.write_text(payload, encoding="utf-8")
                return subprocess.run([sys.executable, "-B", tool.__file__, image, diagnostic],
                                      cwd=root, capture_output=True, encoding="utf-8")

            ok = run(json.dumps(event()))
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertEqual(json.loads(ok.stdout), tool.explain_probe_stop(build(), event()))
            for bad in ("{", '{"pc":4096,"pc":4096,"category":"explicit_stop","status":1}'):
                error = run(bad)
                self.assertEqual(error.returncode, 2)
                self.assertEqual(error.stdout, "")
            self.assertEqual(set(root.iterdir()), {image, diagnostic})
            self.assertEqual(image.read_bytes(), build())


if __name__ == "__main__":
    unittest.main()
