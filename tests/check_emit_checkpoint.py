"""Synthetic fixtures only. Compare against the existing Python emitter."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from check_rpx import build
from check_import_sites import fixture
from ppc_link import emit_sparse_functions
from tools import emit_checkpoint as tool


def recipe():
    return dict(name="probe_init", start="0x1000", end="0x1004",
                stops=[], skips=[], allowed_slots=[7],
                calls=[dict(address="0x1000", slot=7, target="0x101c")])


def imported():
    spec = recipe()
    spec["calls"][0]["target"] = {"module": "fixture", "symbol": "First"}
    return spec


def expected(data, **options):
    source = emit_sparse_functions({0x1000: data}, 0x1000, permit_dynamic=False,
                                   checkpoint=True, import_calls={0x1000: 7}, **options)
    return source.replace("int guest_calls(", "int probe_init(")


class CheckpointTests(unittest.TestCase):
    def test_local_relocated_not_placeholder(self):
        # Original bl +0 becomes bl +0x1c after REL24.
        self.assertEqual(tool.emit_checkpoint(build(), recipe()),
                         expected(bytes.fromhex("4800001d")))
        for wrong in ("0x1000", "0x1018", {"module": "fixture", "symbol": "First"}):
            spec = recipe()
            spec["calls"][0]["target"] = wrong
            with self.assertRaises(ValueError):
                tool.emit_checkpoint(build(), spec)

    def test_named_import_and_link(self):
        raw = fixture()
        self.assertEqual(tool.emit_checkpoint(raw, imported()),
                         expected(bytes.fromhex("48000001")))
        for key in ("module", "symbol"):
            spec = imported()
            spec["calls"][0]["target"][key] = "Other"
            with self.assertRaises(ValueError):
                tool.emit_checkpoint(raw, spec)
        for word in (0x48000000, 0x48000003, 0x60000001):
            with self.assertRaises(ValueError):
                tool.emit_checkpoint(fixture(branch=word), imported())
        with self.assertRaises(ValueError):
            tool.emit_checkpoint(raw, recipe())

    def test_stops_and_skips(self):
        spec = dict(recipe(), start="0x1020", end="0x1030",
                    calls=[dict(address="0x1024", slot=7, target="0x1040")],
                    skips=["0x1028"], stops=["0x102c"])
        source = tool.emit_checkpoint(build(chain=True), spec)
        data = bytes.fromhex("7d6802a6 4800001d 38630003 7d6803a6")
        ref = emit_sparse_functions({0x1020: data}, 0x1020, checkpoint=True,
                                    permit_dynamic=False, import_calls={0x1024: 7},
                                    checkpoint_skips=[0x1028], checkpoint_stops=[0x102c])
        self.assertEqual(source, ref.replace("guest_calls", "probe_init"))
        self.assertIn("return -8;", source)
        self.assertIn("explicit checkpoint", source)

    def test_missing_or_unresolved(self):
        with self.assertRaises(ValueError):
            tool.emit_checkpoint(build(), dict(recipe(), calls=[]))
        with self.assertRaises(ValueError):
            tool.emit_checkpoint(fixture(), dict(imported(), calls=[]))
        # An undefined symbol is not a local bl +0, even with a matching recipe.
        spec = dict(recipe(), start="0x1010", end="0x1014",
                    calls=[dict(address="0x1010", slot=7, target="0x1010")])
        with self.assertRaises(ValueError):
            tool.emit_checkpoint(build(), spec)
        with self.assertRaises(ValueError):
            tool.emit_checkpoint(fixture(), dict(recipe(), start="0x1008", end="0x1010",
                                                  calls=[], skips=["0x1008", "0x100c"]))

    def test_local_noncall_and_unrelocated_branch(self):
        # A plain bl without a relocation can still have a proven .text target.
        spec = dict(recipe(), start="0x1010", end="0x1014",
                    calls=[dict(address="0x1010", slot=7, target="0x1010")])
        self.assertIn("guest_import(s, 7u)", tool.emit_checkpoint(fixture(), spec))
        spec.update(start="0x1008", end="0x100c")
        spec["calls"][0]["address"] = "0x1008"
        with self.assertRaises(ValueError):
            tool.emit_checkpoint(build(), spec)

    def test_backward_bl_and_data_relocation(self):
        raw = bytearray(build(chain=True))
        # Change only the last REL24 symbol to the earlier .text symbol at 0x101c.
        old = struct.pack(">IIi", 0x1024, (6 << 8) | 10, 0)
        pos = raw.index(old)
        spec = dict(recipe(), start="0x1024", end="0x1028",
                    calls=[dict(address="0x1024", slot=7, target="0x101c")])
        struct.pack_into(">IIi", raw, pos, 0x1024, (1 << 8) | 10, 0)
        self.assertIn("guest_import(s, 7u)", tool.emit_checkpoint(bytes(raw), spec))
        # ADDR32 with an addend producing the same branch word is not a call relocation.
        struct.pack_into(">IIi", raw, pos, 0x1024, (1 << 8) | 1, 0x4bfffff9 - 0x101c)
        with self.assertRaisesRegex(ValueError, "non-REL24"):
            tool.emit_checkpoint(bytes(raw), spec)

    def test_local_halfwords_are_applied(self):
        spec = dict(recipe(), start="0x1008", end="0x1010", calls=[], allowed_slots=[])
        ref = emit_sparse_functions({0x1008: bytes.fromhex("3c601235 38638000")},
                                    0x1008, checkpoint=True, permit_dynamic=False)
        self.assertEqual(tool.emit_checkpoint(build(), spec), ref.replace("guest_calls", "probe_init"))

    def test_strict_recipe(self):
        call = recipe()["calls"][0]
        for change in (dict(name="bad();"), dict(name="int"), dict(name="guest_import"),
                       dict(name="f_00001000"), dict(end="0x1002"), dict(end="0x1000"),
                       dict(end="0x11004"), dict(start="0x2000", end="0x2004"),
                       dict(allowed_slots=[8]), dict(allowed_slots=[True]),
                       dict(stops=["0x1000"]), dict(skips=["0x1004"]),
                       dict(calls=[call, call]), dict(back_edges=1), dict(extra=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                tool.emit_checkpoint(build(), dict(recipe(), **change))
        for slot in (True, 0, 65536, -1, "7"):
            spec = recipe()
            spec["calls"][0]["slot"] = slot
            with self.assertRaises(ValueError):
                tool.emit_checkpoint(build(), spec)

    def test_atomic_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, config, dest = [Path(tmp) / s for s in ("sample.rpx", "recipe.json", "out.c")]
            src.write_bytes(build())

            def run(output):
                return subprocess.run([sys.executable, "-B", tool.__file__, src, config, output],
                                      cwd=tmp, capture_output=True)

            config.write_text(json.dumps(recipe()), encoding="utf-8")
            self.assertEqual(run(dest).returncode, 0)
            original = dest.read_bytes()
            self.assertEqual(original, expected(bytes.fromhex("4800001d")).encode())
            self.assertEqual(run(src).returncode, 2)
            self.assertEqual(src.read_bytes(), build())
            for bad in (json.dumps(dict(recipe(), allowed_slots=[])),
                        json.dumps(dict(recipe(), calls=[])), '{"name":',
                        '{"name":"bad",' + json.dumps(recipe())[1:]):
                config.write_text(bad, encoding="utf-8")
                result = run(dest)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(dest.read_bytes(), original)
            self.assertEqual(set(Path(tmp).iterdir()), {src, config, dest})


if __name__ == "__main__":
    unittest.main()
