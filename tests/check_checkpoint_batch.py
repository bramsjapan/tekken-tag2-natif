"""A-07: compare the batch path with A-04 on synthetic RPX images."""
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from check_rpx import build
from check_import_sites import fixture
from check_emit_checkpoint import imported, recipe
from rpx_image import RPX
from tools import emit_checkpoint as checkpoint
from tools import run_native_probe as probe


def caller(name="caller", start="0x1020", end="0x1034", slot=7):
    return dict(recipe(), name=name, start=start, end=end, allowed_slots=[slot],
                calls=[dict(address="0x1024", slot=slot, target="0x1040")])


def halfwords():
    return dict(recipe(), name="pair", start="0x1008", end="0x1010",
                calls=[], allowed_slots=[])


def plan_at(root, raw, specs):
    rpx, plan = root / "synthetic.rpx", root / "plan.json"
    rpx.write_bytes(raw)
    (root / "unused.c").write_text("int main(void) { return 0; }\n", encoding="utf-8")
    blocks = []
    for i, spec in enumerate(specs):
        path = root / f"{i}.json"
        path.write_text(json.dumps(spec), encoding="utf-8")
        blocks.append(dict(recipe=path.name, output=f"block{i}.c"))
    plan.write_text(json.dumps(dict(harness="unused.c", blocks=blocks)), encoding="utf-8")
    return rpx, plan


class BatchTests(unittest.TestCase):
    def assert_equivalent(self, raw, a, b):
        for specs in ([a, b], [b, a]):
            with self.subTest(order=[s["name"] for s in specs]):
                expected = [checkpoint.emit_checkpoint(raw, s).encode() for s in specs]
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    rpx, plan = plan_at(root, raw, specs)
                    paths, _ = probe.generate(rpx, plan, root)
                    self.assertEqual([p.read_bytes() for p in paths], expected)

    def assert_rejected(self, raw, good, bad, message):
        checkpoint.emit_checkpoint(raw, good)
        with self.assertRaisesRegex(ValueError, message):
            checkpoint.emit_checkpoint(raw, bad)
        for specs in ([good, bad], [bad, good]):
            with self.subTest(first=specs[0]["name"]), tempfile.TemporaryDirectory() as tmp:
                rpx, plan = plan_at(Path(tmp), raw, specs)
                with patch.object(probe.sys, "platform", "linux"), \
                        patch.object(probe.subprocess, "run") as run:
                    with self.assertRaisesRegex(probe.ProbeError, "generation.*" + message):
                        probe.run_probe(rpx, plan)
                    run.assert_not_called()

    def test_disjoint_and_halfwords(self):
        # The gap contains an unnamed import and an undefined symbol.
        self.assert_equivalent(build(chain=True), halfwords(), caller())

    def test_overlapping_calls_have_independent_slots(self):
        inner = caller("inner", "0x1024", "0x102c", slot=19)
        self.assert_equivalent(build(chain=True), caller(), inner)

    def test_shared_import(self):
        first, second = imported(), imported()
        second.update(name="another", allowed_slots=[11])
        second["calls"][0]["slot"] = 11
        self.assert_equivalent(fixture(), first, second)
        second["calls"][0]["target"]["symbol"] = "Second"
        self.assert_rejected(fixture(), first, second, "target mismatch")
        second["calls"] = []
        self.assert_rejected(fixture(), first, second, "unjustified relocation")

    def test_bad_local_target_or_permission_cannot_borrow_a_good_binding(self):
        bad = caller("inner", "0x1024", "0x102c")
        bad["calls"][0]["target"] = "0x1024"
        self.assert_rejected(build(chain=True), caller(), bad, "target mismatch")
        bad = dict(caller("denied"), allowed_slots=[1])
        self.assert_rejected(build(chain=True), caller(), bad, "unauthorized slot")

    def test_disjoint_unresolved_and_range_errors(self):
        unresolved = dict(recipe(), name="missing", start="0x1010", end="0x1014",
                          calls=[dict(address="0x1010", slot=7, target="0x1010")])
        self.assert_rejected(build(), recipe(), unresolved, "unjustified relocation")
        self.assert_rejected(build(), recipe(), dict(halfwords(), end="0x100e"), "unaligned")
        self.assert_rejected(build(), recipe(), dict(halfwords(), end="0x1024"), "outside|inside")

    def test_overlapping_writes_rejected_only_where_selected(self):
        # A second relocation overlaps the low half of the call at 0x1000.
        raw = build(extra_reloc=(0x1002, 4, 4))
        self.assert_rejected(raw, halfwords(), recipe(), "overlapping")

    def test_data_relocation_cannot_create_a_call(self):
        raw = bytearray(build(chain=True))
        site = raw.index(struct.pack(">IIi", 0x1024, (6 << 8) | 10, 0))
        # A local ADDR32 with this addend also writes 0x4800001d (bl +28).
        struct.pack_into(">IIi", raw, site, 0x1024, (6 << 8) | 1, 0x4800001d - 0x1040)
        self.assert_rejected(bytes(raw), recipe(), caller(), "non-REL24")

    def test_internal_boundaries_do_not_disappear(self):
        # A-04 uses word-aligned bounds, so exercise actual partial writes at
        # the RPX byte-range layer. The full span contains the exact same REL24.
        raw = build()
        full = (0x1000, 0x1004)
        RPX(raw).report(apply_local=True, ranges=[full])
        for bad in ((0x1000, 0x1002), (0x1002, 0x1004)):
            with self.assertRaisesRegex(ValueError, "crosses selected"):
                RPX(raw).report(apply_local=True, ranges=[bad])
            for spans in ([full, bad], [bad, full], [bad]):
                with self.assertRaisesRegex(ValueError, "crosses selected"):
                    list(RPX(raw).relocation_batch(spans))

    def test_out_of_range_structural_errors_are_still_checked(self):
        raw = build(chain=True, symbol_overflow=True)  # corrupt .rela.data
        for spec in (caller(), halfwords()):
            with self.assertRaisesRegex(ValueError, "symbol index"):
                checkpoint.emit_checkpoint(raw, spec)
        with self.assertRaisesRegex(ValueError, "symbol index"):
            list(checkpoint.emit_batch(raw, [caller(), halfwords()]))

    def test_full_table_scans(self):
        # build(chain=True) has six .text RELA entries and two .data entries.
        raw, specs = build(chain=True), [recipe(), caller()]
        original = struct.iter_unpack
        scans = []

        def track(fmt, buf):
            if fmt == ">IIi":
                scans.append(len(buf) // 12)
            return original(fmt, buf)

        with patch.object(struct, "iter_unpack", side_effect=track):
            expected = [checkpoint.emit_checkpoint(raw, s) for s in specs]
            self.assertCountEqual(scans, [6] * 8 + [2] * 6)
            scans.clear()
            self.assertEqual(list(checkpoint.emit_batch(raw, specs)), expected)
            self.assertCountEqual(scans, [6, 2])
            scans.clear()
            self.assertEqual(list(checkpoint.emit_batch(raw, specs[:1])), expected[:1])
            self.assertCountEqual(scans, [6] * 4 + [2] * 3)
