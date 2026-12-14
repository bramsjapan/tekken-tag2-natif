"""Native PPC32 comparison and branch checks on synthetic fragments."""
import ctypes
from itertools import product
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ppc_link import BLR, emit_calls

VALUES = (0, 1, 0x8000, 0x7fffffff, 0x80000000, 0xffff8000, 0xffffffff)
SEEDS = (0x01234567, 0xfedcba98)
XERS = (0x65432109, 0xe5432109)
U32 = ctypes.c_uint32


def compare(field, signed, immediate=False):
    # cmp[w]/cmpl[w] r3,r4 or cmpwi/cmplwi r3,0x8000.
    if immediate:
        return (0x2c038000 if signed else 0x28038000) | (field << 23)
    return (0x7c032000 if signed else 0x7c032040) | (field << 23)


def read_field(field):
    # For each LT/GT/EQ/SO bit, skip the addition when that bit is clear.
    for bit, weight in enumerate((8, 4, 2, 1)):
        yield 0x40800008 | ((4 * field + bit) << 16)  # bc 4,BI,+8
        yield 0x38a50000 | weight                     # addi r5,r5,weight


def relation(a, b, signed, xer):
    # Python signed integers, without the translator's sign-bit transform.
    if signed:
        a, b = (int.from_bytes(x.to_bytes(4, "big"), "big", signed=True)
                for x in (a, b))
    return (8 if a < b else 4 if a > b else 2) + (xer >> 31)


def expected_cr(seed, updates):
    # CR0 is the leftmost hex digit. Preserve every other digit verbatim.
    digits = list(f"{seed:08x}")
    for field, value in updates.items():
        digits[field] = f"{value:x}"
    return int("".join(digits), 16)


class CRMatrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        source = Path(tmp.name) / "matrix.c"
        library = source.with_suffix(".so")
        parts = []
        cls.runs = {}

        def add(key, *instructions):
            pc = 0x1000 + len(parts) * 0x100
            code = struct.pack(f">{len(instructions)+1}I", *instructions, BLR)
            name = f"fragment_{len(parts)}"
            generated = emit_calls(code, pc, {pc: len(code)}, pc)
            parts.append(f"#define guest_calls {name}\n{generated}\n#undef guest_calls\n")
            cls.runs[key] = name

        for field, signed, immediate in product(range(8), (False, True), (False, True)):
            add((field, signed, immediate), compare(field, signed, immediate),
                *read_field(field))

        # Signed CR2 and unsigned CR6 disagree on LT. Change only BI's field
        # in the negative control. A taken branch leaves r5 at zero.
        for selected in (2, 6):
            add(selected, compare(2, True), compare(6, False),
                0x41800008 | ((4 * selected) << 16), 0x38a00001)

        table = ", ".join(cls.runs.values())
        parts.append("static int (*const fragments[])(State *) = {" + table + "};\n")
        parts.append(r"""
int run(u32 index, u32 a, u32 b, u32 cr, u32 xer, u32 *out) {
    State s = {.cr = cr, .xer = xer, .lr = 0x1234, .ctr = 0x5678};
    s.r[3] = a;
    s.r[4] = b;
    int status = fragments[index](&s);
    out[0] = s.cr;
    out[1] = s.r[5];
    if (s.xer != xer || s.lr != 0x1234 || s.ctr != 0x5678 ||
        s.r[3] != a || s.r[4] != b) return -100;
    return status;
}
""")
        source.write_text("".join(parts), encoding="utf-8")
        subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2",
                        "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
                        "-I", str(ROOT), str(source), "-o", str(library)], check=True)
        cls.native = ctypes.CDLL(str(library))
        cls.native.run.argtypes = [U32] * 5 + [ctypes.POINTER(U32)]
        cls.native.run.restype = ctypes.c_int
        cls.indices = {key: i for i, key in enumerate(cls.runs)}

    def execute(self, key, a, b, seed, xer, cr, marker):
        out = (U32 * 2)()
        status = self.native.run(self.indices[key], a, b, seed, xer, out)
        case = f"{key} a={a:#010x} b={b:#010x} CR={seed:#010x} XER={xer:#010x}"
        self.assertEqual(status, 0, case)
        self.assertEqual(hex(out[0]), hex(cr), case)
        self.assertEqual(out[1], marker, "branch marker " + case)

    def test_register_comparisons(self):
        for field, signed, a, b, seed, xer in product(
                range(8), (False, True), VALUES, VALUES, SEEDS, XERS):
            bits = relation(a, b, signed, xer)
            self.execute((field, signed, False), a, b, seed, xer,
                         expected_cr(seed, {field: bits}), bits)

    def test_immediate_extension(self):
        for field, signed, a, seed, xer in product(
                range(8), (False, True), VALUES, SEEDS, XERS):
            rhs = 0xffff8000 if signed else 0x8000
            bits = relation(a, rhs, signed, xer)
            self.execute((field, signed, True), a, 0xdeadbeef, seed, xer,
                         expected_cr(seed, {field: bits}), bits)

    def test_opposite_fields(self):
        for a, b, xer in product((0x80000000, 0xffffffff), (0, 0x7fffffff), XERS):
            cr = expected_cr(SEEDS[0], {2: 8 + (xer >> 31), 6: 4 + (xer >> 31)})
            self.execute(2, a, b, SEEDS[0], xer, cr, 0)
            self.execute(6, a, b, SEEDS[0], xer, cr, 1)

    def test_wrong_field_is_detected(self):
        # Same oracle for both runs. Only a branch-marker mismatch counts.
        args = (0x80000000, 0x7fffffff, 0x01234567, 0x65432109, 0x01834547, 0)
        self.execute(2, *args)
        with self.assertRaisesRegex(AssertionError, "branch marker"):
            self.execute(6, *args)


if __name__ == "__main__":
    unittest.main()
