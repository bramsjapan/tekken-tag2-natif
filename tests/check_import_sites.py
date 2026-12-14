"""Named imports in a synthetic Cafe image. No external binaries required."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

from check_rpx import build
from rpx_image import ALLOC, IMPORTS, RPX
from tools import list_import_sites as sites


def fixture(*, branch=0x48000001, bad_name=False, bad_link=False, extra=b""):
    """Extend check_rpx's fixture with named symbols and a data import."""
    raw = bytearray(build())
    image = RPX(bytes(raw))
    shoff, = struct.unpack_from(">I", raw, 32)
    headers = [list(struct.unpack_from(">10I", raw, shoff + 40 * i))
               for i in range(len(image.sections))]

    def replace(name, payload):
        headers[image.index(name)][4:6] = len(raw), len(payload)
        raw.extend(payload)

    names = image.section_data(image.index(".shstrtab"))
    replace(".shstrtab", names + b".dimport_state\0")
    data_index = len(headers)
    headers.append([len(names), IMPORTS, ALLOC, 0x5000, len(raw), 16, 0, 0, 4, 0])
    raw.extend(bytes(16))
    text = struct.pack(">5I", branch, 0x48000000, 0x3c600000, 0x38630000, 0x48000001)
    replace(".text", struct.pack(">I", len(text)) + zlib.compress(text))
    replace(".data", struct.pack(">3I", 0, 0, 0x48000001))
    replace(".strtab", b"\0First\0Second\0Value\0")
    if bad_link:
        headers[image.index(".symtab")][6] = image.index(".text")

    def symbol(name, section, addr, info):
        return struct.pack(">IIIBBH", name, addr, 0, info, 0, section)

    functions = image.index(".fimport_fixture")
    replace(".symtab", bytes(16) + symbol(1, functions, 0x3008, 0x12)
            + symbol(7, functions, 0x300c, 0x12)
            + symbol(999 if bad_name else 14, data_index, 0x5008, 0x11))

    def rel(addr, index, kind):
        return struct.pack(">IIi", addr, index * 256 + kind, 0)

    # Deliberately unsorted. A data word also looks like a linked branch.
    replace(".rela.text", rel(0x1004, 2, 10) + rel(0x1000, 1, 10)
            + rel(0x100a, 2, 6) + rel(0x100e, 2, 4) + extra)
    replace(".rela.data", rel(0x2000, 1, 1) + rel(0x2004, 3, 1) + rel(0x2008, 1, 10))
    struct.pack_into(">I", raw, 32, len(raw))
    struct.pack_into(">H", raw, 48, len(headers))
    return bytes(raw) + b"".join(struct.pack(">10I", *h) for h in headers)


class ImportSites(unittest.TestCase):
    def test_exact_static_sites(self):
        rows = sites.list_import_sites(RPX(fixture()), 0x1000, 0x200c)
        self.assertEqual([(r["address"], r["module"], r["symbol"], r["type"],
                           r["category"]) for r in rows], [
            ("0x00001000", "fixture", "First", "REL24", "static_direct_call"),
            ("0x00001004", "fixture", "Second", "REL24", "branch_without_link"),
            ("0x0000100a", "fixture", "Second", "ADDR16_HA", "function_reference"),
            ("0x0000100e", "fixture", "Second", "ADDR16_LO", "function_reference"),
            ("0x00002000", "fixture", "First", "ADDR32", "function_reference"),
            ("0x00002004", "state", "Value", "ADDR32", "data_reference"),
            ("0x00002008", "fixture", "First", "REL24", "unclassified"),
        ])

    def test_range_uses_relocation_start(self):
        image = RPX(fixture())
        self.assertEqual([r["address"] for r in sites.list_import_sites(image, 0x100a, 0x100e)],
                         ["0x0000100a"])
        self.assertEqual(sites.list_import_sites(image, 0x1001, 0x1004), [])
        for bounds in [(-1, 1), (1, 1), (5, 4), (0, 0x100000001)]:
            with self.assertRaises(ValueError):
                sites.list_import_sites(image, *bounds)

    def test_no_inference_from_relocation_alone(self):
        for word in (0x48000003, 0x60000001):
            with self.subTest(word=word):
                rows = sites.list_import_sites(RPX(fixture(branch=word)), 0x1000, 0x1004)
                self.assertEqual(rows[0]["category"], "unclassified")

    def test_data_halfword_and_nonzero_branch_addend(self):
        extra = (struct.pack(">IIi", 0x1010, (1 << 8) | 10, 4)
                 + struct.pack(">IIi", 0x1008, (3 << 8) | 6, 0))
        rows = sites.list_import_sites(RPX(fixture(extra=extra)), 0x1008, 0x1014)
        self.assertEqual((rows[0]["symbol"], rows[0]["type"], rows[0]["category"]),
                         ("Value", "ADDR16_HA", "data_reference"))
        self.assertEqual((rows[-1]["addend"], rows[-1]["category"]), (4, "unclassified"))

    def test_local_and_undefined_are_not_imports(self):
        self.assertEqual(sites.list_import_sites(RPX(build()), 0x1008, 0x1014), [])

    def test_inconsistent_input(self):
        for raw in (build(symbol_overflow=True), build(), fixture(bad_name=True),
                    fixture(bad_link=True), fixture(extra=struct.pack(">IIi", 0x1002, 260, 0))):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                sites.list_import_sites(RPX(raw), 0, 1 << 32)

    def test_cli_static_only_no_partial_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.rpx"
            cmd = [sys.executable, "-B", sites.__file__, str(path), "0x1000", "0x2008"]
            path.write_bytes(fixture())
            run = subprocess.run(cmd, cwd=tmp, capture_output=True, check=True)
            data = json.loads(run.stdout)
            self.assertEqual(data["scope"], "static_only")
            self.assertEqual(len(data["sites"]), 6)
            self.assertEqual(path.read_bytes(), fixture())
            path.write_bytes(fixture(bad_name=True))
            run = subprocess.run(cmd, cwd=tmp, capture_output=True)
            self.assertEqual(run.returncode, 2)
            self.assertEqual(run.stdout, b"")
            self.assertIn(b"invalid bounded string", run.stderr)


if __name__ == "__main__":
    unittest.main()
