"""Synthetic PPC32 xori and a zero-count/shift sequence, run natively."""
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


def translate(*words):
    blob = struct.pack(f">{len(words)+1}I", *words, BLR)
    return emit_sparse_functions({0x1000: blob}, 0x1000)


def xori(ra, rs, ui):
    return (26 << 26) | (rs << 21) | (ra << 16) | ui


HARNESS = r"""
#include <string.h>

static State initial(void) {
    State s = {.cr=0x5a79c381u, .xer=0xe0000042u, .lr=0x1234,
               .ctr=0x87654321u, .loop_budget=17};
    for (u32 i=0; i<32; ++i) {
        s.r[i] = 0xbadc0000u + i;
        s.fpr[i] = 0x1234567800000000ull + i;
    }
    return s;
}

static int matches(State *s, const State *want) {
    return guest_calls(s) == 0 &&
           !memcmp(s->r, want->r, sizeof s->r) &&
           !memcmp(s->fpr, want->fpr, sizeof s->fpr) &&
           s->cr == want->cr && s->xer == want->xer &&
           s->lr == want->lr && s->ctr == want->ctr &&
           s->loop_budget == want->loop_budget;
}
"""


def native(words, body):
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "check.c"
        binary = Path(tmp) / "check"
        source.write_text(translate(*words) + HARNESS + body, encoding="utf-8")
        subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2",
                        "-Wall", "-Wextra", "-Werror", "-I", str(ROOT),
                        str(source), "-o", str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=5)


class XoriTests(unittest.TestCase):
    def test_unsigned_immediate_and_alias(self):
        native([xori(4, 3, 0x8001), xori(5, 5, 0xffff), xori(6, 3, 0)], r"""
int main(void) {
    State s = initial();
    s.r[3] = 0x1234ffffu;
    s.r[5] = 0x8000a55au;
    State want = s;
    want.r[4] = 0x12347ffeu;
    want.r[5] = 0x80005aa5u;
    want.r[6] = 0x1234ffffu;
    return !matches(&s, &want);
}
""")

    def test_r0_source_and_destination(self):
        native([xori(31, 0, 0x8000), xori(0, 7, 0xff)], r"""
int main(void) {
    State s = initial();
    s.r[0] = 0xfedc8000u;
    s.r[7] = 0x112233aau;
    State want = s;
    want.r[31] = 0xfedc0000u;
    want.r[0] = 0x11223355u;
    return !matches(&s, &want);
}
""")

    def test_xori_cntlzw_srwi(self):
        # xori r4,r3,1; cntlzw r5,r4; srwi r6,r5,5 (rlwinm r6,r5,27,5,31)
        native([xori(4, 3, 1), 0x7c850034, 0x54a6d97e], r"""
int main(void) {
    for (u32 input=0; input<=1; ++input) {
        State s = initial();
        s.r[3] = input;
        State want = s;
        want.r[4] = input ? 0 : 1;
        want.r[5] = input ? 32 : 31;
        want.r[6] = input;
        if (!matches(&s, &want)) return 1 + input;
    }
    return 0;
}
""")

    def test_xoris_still_rejected(self):
        with self.assertRaisesRegex(ValueError, "unsupported opcode"):
            translate((27 << 26) | (3 << 21) | (4 << 16) | 1)


if __name__ == "__main__":
    unittest.main()
