"""Synthetic indexed byte stores, without base update."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ppc_link import BLR, emit_sparse_functions


def translate(rs, ra, rb, xo=215, rc=0):
    word = (31 << 26) | (rs << 21) | (ra << 16) | (rb << 11) | (xo << 1) | rc
    return emit_sparse_functions({0x1000: struct.pack(">II", word, BLR)}, 0x1000)


HARNESS = r"""
#include <string.h>

/* Only 0x2001 may change. The last sentinel is outside the guest region. */
static int check(u32 r0, u32 r3, u32 r4, u32 r5, u32 permissions, int status, u8 middle) {
    u8 mem[] = {0x41, 0x55, 0xcc, 0x77};
    const u8 expected[] = {0x41, middle, 0xcc, 0x77};
    PpcRegion region = {mem, 0x2000, 3, permissions};
    State s = {.regions=&region, .region_count=1, .lr=0x1234, .ctr=0x5678,
               .cr=0x89abcdef, .xer=0xfedcba98, .loop_budget=9};
    for (unsigned i=0; i<32; ++i) {
        s.r[i] = 0x11000000u + i;
        s.fpr[i] = 0x1234567800000000ull + i;
    }
    s.r[0]=r0; s.r[3]=r3; s.r[4]=r4; s.r[5]=r5;
    State before = s;
    return guest_calls(&s) == status && !memcmp(mem, expected, sizeof mem) &&
           !memcmp(s.r, before.r, sizeof s.r) && !memcmp(s.fpr, before.fpr, sizeof s.fpr) &&
           s.lr == before.lr && s.ctr == before.ctr && s.cr == before.cr &&
           s.xer == before.xer && s.loop_budget == before.loop_budget;
}
"""


class StoreByteIndexed(unittest.TestCase):
    def native(self, registers, checks):
        code = translate(*registers) + HARNESS + "int main(void) {\n" + checks + "\nreturn 0;\n}\n"
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "probe.c"
            exe = Path(tmp) / "probe"
            source.write_text(code, encoding="utf-8")
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-I", str(ROOT),
                            str(source), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=5)

    def test_unaligned_terminator_wrap_and_failed_stores(self):
        self.native((3, 4, 5), r"""
        if (!check(7, 0xabcdef00, 0x2000, 1, PPC_WRITE, 0, 0)) return 1;
        if (!check(7, 0x123456ab, 0xffffffffu, 0x2002, PPC_WRITE, 0, 0xab)) return 2;
        if (!check(7, 0x123456ab, 0x2000, 1, PPC_READ, -1, 0x55)) return 3;
        if (!check(7, 0x123456ab, 0x2000, 3, PPC_WRITE, -1, 0x55)) return 4;
        """)

    def test_zero_base_ignores_r0_but_zero_index_reads_it(self):
        self.native((3, 0, 5), "if (!check(9, 0x80, 0, 0x2001, PPC_WRITE, 0, 0x80)) return 1;")
        self.native((3, 4, 0), "if (!check(1, 0x81, 0x2000, 0, PPC_WRITE, 0, 0x81)) return 1;")

    def test_source_can_be_base_or_index(self):
        self.native((4, 4, 5), "if (!check(7, 0, 0x1ffb, 6, PPC_WRITE, 0, 0xfb)) return 1;")
        self.native((5, 4, 5), "if (!check(7, 0, 0x1ffb, 6, PPC_WRITE, 0, 6)) return 1;")

    def test_update_and_reserved_bit_still_rejected(self):
        for xo, rc in ((247, 0), (215, 1)):
            with self.subTest(xo=xo, rc=rc), self.assertRaisesRegex(ValueError, "unsupported opcode"):
                translate(3, 4, 5, xo, rc)


if __name__ == "__main__":
    unittest.main()
