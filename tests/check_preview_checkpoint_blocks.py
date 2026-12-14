"""Static previews on public synthetic images; no compiler or probe required."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

from check_rpx import build
from check_import_sites import fixture
from rpx_image import RPX
from tools import preview_checkpoint_blocks as tool


def span(start, end):
    return {"start": hex(start), "end": hex(end)}


def words(*instructions, base=0x1000):
    # Use the unrelocated suffix of build() after the last RELA at 0x1010.
    raw = bytearray(build())
    image = RPX(bytes(raw))
    ti = image.index(".text")
    text = image.section_data(ti)[:20] + struct.pack(f">{len(instructions)}I", *instructions)
    payload = struct.pack(">I", len(text)) + zlib.compress(text)
    shoff, = struct.unpack_from(">I", raw, 32)
    struct.pack_into(">II", raw, shoff + 40 * ti + 16, len(raw), len(payload))
    if base != 0x1000:
        # Rebase the entry, .text, its local symbol and RELA sites as a unit.
        struct.pack_into(">I", raw, 24, base)
        struct.pack_into(">I", raw, shoff + 40 * ti + 12, base)
        symtab = image.sections[image.index(".symtab")]
        struct.pack_into(">I", raw, symtab.offset + 16 + 4, base + 0x1c)
        rela = image.sections[image.index(".rela.text")]
        for offset in range(rela.offset, rela.offset + rela.size, 12):
            pc, = struct.unpack_from(">I", raw, offset)
            struct.pack_into(">I", raw, offset, base + pc - 0x1000)
    return bytes(raw) + payload


class PreviewTests(unittest.TestCase):
    def test_keep_scanning_without_following_branches(self):
        raw = words(0x04000000, 0x38630001, 0x4e800421, 0x48000008, 0xfc000000,
                    0x04000000)
        report = tool.preview(raw, [span(0x1014, 0x1028)])
        self.assertEqual(report["scope"], "static_only")
        rows = report["sites"]
        self.assertEqual([(r["pc"], r["category"]) for r in rows], [
            ("0x00001014", "rejected"), ("0x0000101c", "dependency"),
            ("0x00001020", "dependency"), ("0x00001024", "rejected")])
        self.assertNotIn("target", rows[1])
        self.assertEqual(rows[2]["target"]["address"], "0x00001028")

    def test_one_scan_sorted_imports_and_references(self):
        original = RPX.report
        with patch.object(RPX, "report", autospec=True, side_effect=original) as scan:
            report = tool.preview(fixture(), [span(0x1004, 0x1014), span(0x1000, 0x1004)])
            self.assertEqual(scan.call_count, 1)
        rows = report["sites"]
        self.assertEqual([r["pc"] for r in rows], [f"0x{pc:08x}" for pc in range(0x1000, 0x1014, 4)])
        self.assertEqual(rows[0]["target"], dict(kind="import", module="fixture", symbol="First"))
        self.assertEqual(rows[1]["target"]["symbol"], "Second")
        self.assertEqual(rows[1]["reason"], "branch_without_link")
        for r in rows[2:4]:
            self.assertEqual(r["reason"], "function_reference")
            self.assertNotIn("target", r)
        self.assertEqual(rows[4]["target"]["address"], "0x00001010")

    def test_local_rel24_and_undefined_placeholder(self):
        rows = tool.preview(build(), [span(0x1000, 0x1004), span(0x1010, 0x1014)])["sites"]
        self.assertEqual(rows[0]["target"]["address"], "0x0000101c")
        self.assertEqual(rows[1]["category"], "indeterminate")
        self.assertNotIn("target", rows[1])

    def test_ambiguous_site_does_not_hide_later_ranges(self):
        raw = build(extra_reloc=(0x1000, 2, 10))
        with patch.object(RPX, "report", autospec=True, side_effect=RPX.report) as scan:
            rows = tool.preview(raw, [span(0x1000, 0x1004), span(0x1014, 0x1018)])["sites"]
            self.assertEqual(scan.call_count, 1)
        self.assertEqual([r["category"] for r in rows], ["indeterminate", "rejected"])
        self.assertNotIn("target", rows[0])

    def test_data_and_invalid_import_never_become_calls_or_opcodes(self):
        for info in (0x30a, 0x301):
            raw = fixture(extra=struct.pack(">IIi", 0x1010, info, 0))
            row, = tool.preview(raw, [span(0x1010, 0x1014)])["sites"]
            self.assertNotEqual(row["category"], "rejected")
            self.assertNotIn("target", row)
        for raw in (fixture(bad_link=True), fixture(branch=0x04000000)):
            row, = tool.preview(raw, [span(0x1000, 0x1004)])["sites"]
            self.assertEqual(row["category"], "indeterminate")
            self.assertNotIn("target", row)

    def test_branch_context_and_unexpected_emitter_error(self):
        raw = words(0x4082fffc, 0x4e800420, 0x4d820020, 0x38630001)
        rows = tool.preview(raw, [span(0x1014, 0x1024)])["sites"]
        self.assertEqual([r["category"] for r in rows], ["dependency"] * 3)
        self.assertEqual(rows[0]["target"]["address"], "0x00001010")
        with patch.object(tool, "emit_sparse_functions", side_effect=ValueError("missing context")):
            row, = tool.preview(raw, [span(0x1020, 0x1024)])["sites"]
            self.assertEqual(row["category"], "indeterminate")

    def test_invalid_ranges(self):
        one = span(0x1000, 0x1004)
        for ranges in (None, [], [None], [dict(one, extra=True)], [span(0x1001, 0x1004)],
                       [span(0x1004, 0x1002)], [span(0x1004, 0x1004)], [span(0x1008, 0x1004)],
                       [span(0x2000, 0x2004)], [span(0x1000, 0x1008), one],
                       [span(n, n+4) for n in range(0x1000, 0x1024, 4)]):
            with self.subTest(ranges=ranges), self.assertRaises(ValueError):
                tool.preview(build(chain=True), ranges)
        # Put the large window above the fixture's .data, imports and .bss.
        raw = words(*([0x38630001] * 4097), base=0x5000)
        with self.assertRaises(ValueError):
            tool.preview(raw, [span(0x5014, 0x7014), span(0x7014, 0x9018)])
        self.assertEqual(tool.preview(raw, [span(0x5014, 0x9014)])["sites"], [])

    def test_internal_branch_and_unconfirmed_external_destination(self):
        raw = words(0x48000004, 0x48001000, 0x48001001, 0x4e800020)
        rows = tool.preview(raw, [span(0x1014, 0x1024)])["sites"]
        self.assertEqual([r["pc"] for r in rows], ["0x00001018", "0x0000101c", "0x00001020"])
        for row in rows:
            self.assertEqual(row["category"], "dependency")
            self.assertNotIn("target", row)

    def test_relocated_branch_and_data_word(self):
        raw = build(chain=True)
        image = RPX(raw)
        ti = image.index(".text")
        # Preserve REL24 but clear LK at 0x1024. The encoded b +0 is a placeholder.
        text = bytearray(image.section_data(ti))
        struct.pack_into(">I", text, 0x24, 0x48000000)
        payload = struct.pack(">I", len(text)) + zlib.compress(text)
        data = bytearray(raw)
        shoff, = struct.unpack_from(">I", raw, 32)
        struct.pack_into(">II", data, shoff + 40 * ti + 16, len(raw), len(payload))
        row, = tool.preview(bytes(data) + payload, [span(0x1024, 0x1028)])["sites"]
        self.assertEqual(row["target"]["address"], "0x00001040")
        old = struct.pack(">IIi", 0x1024, 0x60a, 0)
        data = raw.replace(old, struct.pack(">IIi", 0x1024, 0x601, 0))
        row, = tool.preview(data, [span(0x1024, 0x1028)])["sites"]
        self.assertEqual(row["category"], "indeterminate")
        self.assertNotIn("target", row)

    def test_cli_json_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            image, ranges = Path(tmp) / "image.rpx", Path(tmp) / "ranges.json"
            image.write_bytes(fixture())
            command = [sys.executable, "-B", tool.__file__, image, ranges]
            ranges.write_text(json.dumps([span(0x1000, 0x1004)]), encoding="utf-8")
            result = subprocess.run(command, cwd=tmp, capture_output=True, check=True)
            self.assertEqual(json.loads(result.stdout)["sites"][0]["target"]["symbol"], "First")
            ranges.write_text('[{"start":"0x1000","start":"0x1004","end":"0x1008"}]', encoding="utf-8")
            bad = subprocess.run(command, cwd=tmp, capture_output=True)
            self.assertEqual((bad.returncode, bad.stdout), (2, b""))
            self.assertEqual(set(Path(tmp).iterdir()), {image, ranges})


if __name__ == "__main__":
    unittest.main()
