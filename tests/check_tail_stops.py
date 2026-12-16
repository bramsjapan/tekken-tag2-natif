"""B-04: stop before a verified imported b, without binding a service."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from check_checkpoint_batch import plan_at
from check_import_sites import fixture
from rpx_image import RPX
from tools import emit_checkpoint as emit
from tools import run_native_probe as probe


def recipe(pc="0x1004", symbol="Second"):
    return dict(name="tail_probe", start=pc, end=hex(int(pc, 16) + 4),
                stops=[pc], skips=[], calls=[], allowed_slots=[],
                tail_stops=[dict(address=pc, module="fixture", symbol=symbol)])


def image_with_prefix(word=0x38630001):
    # Keep the fixture's second REL24 (b +0). Move the first REL24
    # to the spare bl to leave the prefix (default addi r3,r3,1) unrelocated.
    raw = bytearray(fixture(branch=word))
    image = RPX(bytes(raw))
    rela = image.sections[image.index(".rela.text")].offset
    struct.pack_into(">I", raw, rela + 12, 0x1010)
    return bytes(raw)


class TailStops(unittest.TestCase):
    def rejected(self, raw, spec):
        with self.assertRaises(ValueError):
            emit.emit_checkpoint(raw, spec)
        # Two recipes force the shared relocation scan, even for bad inputs.
        with self.assertRaises(ValueError):
            list(emit.emit_batch(raw, [spec, dict(spec, name="other")]))

    def test_native_stop_and_batch_parity(self):
        raw = image_with_prefix()
        spec = dict(recipe(), start="0x1000")
        other = dict(spec, name="other")
        single = emit.emit_checkpoint(raw, spec)
        self.assertNotIn("guest_import", single)
        self.assertIn("explicit checkpoint before the instruction", single)
        self.assertEqual(list(emit.emit_batch(raw, [spec, other])),
                         [single, emit.emit_checkpoint(raw, other)])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rpx, plan = plan_at(root, raw, [spec, other])
            # No guest_import implementation. Executing b +0 would loop.
            (root / "unused.c").write_text(r"""
#include "ppc_state.h"
extern int tail_probe(State *);
extern int other(State *);
int main(void) {
    State s = {.lr = 0xabcdu, .loop_budget = 3};
    s.r[3] = 40;
    if (tail_probe(&s) != 1 || s.r[3] != 41 || s.lr != 0xabcdu || s.loop_budget != 3)
        return 1;
    if (other(&s) != 1 || s.r[3] != 42 || s.lr != 0xabcdu || s.loop_budget != 3)
        return 2;
    return 0;
}
""", encoding="utf-8")
            if sys.platform == "win32":
                # Compile only this test's fixed synthetic fixture; the general
                # native probe remains Linux-only and checks for ELF images.
                sources, harness = probe.generate(rpx, plan, root)
                exe = root / "tail-check.exe"
                subprocess.run([os.environ.get("CC", "gcc"), "-std=c11", "-O2",
                                "-Wall", "-Wextra", "-I", str(probe.ROOT),
                                *map(str, sources), str(harness), "-o", str(exe)],
                               check=True, timeout=120)
                subprocess.run([str(exe)], check=True, timeout=10)
            else:
                probe.run_probe(rpx, plan)

    def test_annotation_is_local_to_recipe(self):
        raw = fixture()
        good = recipe()
        bad = dict(good, name="unauthorized")
        del bad["tail_stops"]
        with self.assertRaisesRegex(ValueError, "unjustified relocation"):
            emit.emit_checkpoint(raw, bad)
        for specs in ([good, bad], [bad, good]):
            with tempfile.TemporaryDirectory() as tmp:
                rpx, plan = plan_at(Path(tmp), raw, specs)
                with patch.object(probe.sys, "platform", "linux"), \
                        patch.object(probe.subprocess, "run") as run:
                    with self.assertRaisesRegex(probe.ProbeError, "unjustified relocation"):
                        probe.run_probe(rpx, plan)
                    run.assert_not_called()
        self.rejected(raw, dict(bad, tail_stops=[]))

    def test_cli_mismatch_preserves_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, config, dest = root / "test.rpx", root / "recipe.json", root / "out.c"
            src.write_bytes(fixture())
            command = [sys.executable, "-B", emit.__file__, src, config, dest]
            config.write_text(json.dumps(recipe()), encoding="utf-8")
            subprocess.run(command, check=True)
            expected = emit.emit_checkpoint(fixture(), recipe()).encode()
            self.assertEqual(dest.read_bytes(), expected)
            config.write_text(json.dumps(recipe(symbol="First")), encoding="utf-8")
            result = subprocess.run(command, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"tail stop import mismatch at 0x1004", result.stderr)
            self.assertEqual(dest.read_bytes(), expected)

    def test_exact_identity(self):
        for key, value in (("module", "Fixture"), ("symbol", "second")):
            spec = recipe()
            spec["tail_stops"][0][key] = value
            self.rejected(fixture(), spec)

    def test_only_relative_b(self):
        for word in (0x48000001, 0x48000002, 0x60000000):
            with self.subTest(word=hex(word)):
                self.rejected(fixture(branch=word), recipe("0x1000", "First"))

    def test_relocation_constraints(self):
        for kind, addend, symbol in ((1, 0, 2), (10, 4, 2), (10, 0, 3)):
            with self.subTest(kind=kind, addend=addend, symbol=symbol):
                raw = bytearray(fixture())
                image = RPX(bytes(raw))
                off = image.sections[image.index(".rela.text")].offset
                struct.pack_into(">IIi", raw, off, 0x1004, symbol * 256 + kind, addend)
                spec = recipe()
                if symbol == 3:
                    spec["tail_stops"][0].update(module="state", symbol="Value")
                self.rejected(bytes(raw), spec)
        self.rejected(fixture(extra=struct.pack(">IIi", 0x1004, 0x20a, 0)), recipe())

    def test_unused_or_conflicting_annotation(self):
        raw = image_with_prefix()
        plain = dict(recipe("0x1000"), tail_stops=[])
        self.assertEqual(emit.emit_checkpoint(raw, plain),
                         emit.emit_checkpoint(raw, {k: v for k, v in plain.items()
                                                    if k != "tail_stops"}))
        self.rejected(image_with_prefix(0x48000000), recipe("0x1000"))
        self.rejected(raw, dict(recipe(), stops=[]))
        self.rejected(raw, dict(recipe(), stops=[], skips=["0x1004"]))
        item = recipe()["tail_stops"][0]
        for invalid in (None, {}, [item, dict(item, address="0x00001004")],
                        [dict(item, slot=7)], [dict(item, module="")], [42]):
            with self.subTest(invalid=invalid):
                self.rejected(raw, dict(recipe(), tail_stops=invalid))


if __name__ == "__main__":
    unittest.main()
