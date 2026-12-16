"""Synthetic scalar FPR tests. No host floating-point conversions."""
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from ppc_link import BLR, emit_sparse_functions

ROOT = Path(__file__).resolve().parents[1]


def emit(*words):
    block = struct.pack(f">{len(words)+1}I", *words, BLR)
    return emit_sparse_functions({0x1000: block}, 0x1000)


def native(code, harness):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "check.c"
        exe = Path(tmp) / ("check.exe" if os.name == "nt" else "check")
        src.write_text(code + harness, encoding="utf-8")
        subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2",
                        "-Wall", "-Wextra", "-Werror", "-I", str(ROOT),
                        str(src), "-o", str(exe)], check=True, timeout=60)
        subprocess.run([str(exe)], check=True, timeout=15)


class ScalarFPR(unittest.TestCase):
    def test_move_sign_and_alias(self):
        # fmr f0,f31; fneg f1,f31; fabs f2,f31; fnabs f3,f31; fneg f31,f31
        native(emit(0xfc00f890, 0xfc20f850, 0xfc40fa10, 0xfc60f910, 0xffe0f850), r"""
#include <stdio.h>
int main(void) {
    const u64 sign=1ull<<63;
    const u64 cases[]={0,1,0xfffffffffffffull,0x10000000000000ull,
        0x3ff0000000000000ull,0x7fefffffffffffffull,0x7ff0000000000000ull,
        0x7ff000000000cafeull,0x7ff800000000beefull};
    u64 seed=37;
    for(unsigned i=0;i<4114;i++) {
        seed=seed*6364136223846793005ull+1;
        u64 x=i<18 ? cases[i/2] | ((i&1)?sign:0) : seed;
        u64 mag=x%sign;
        State s={.cr=0x87654321u,.lr=0x4568,.xer=0xabcdef01u};
        for(unsigned j=0;j<32;j++) {s.fpr[j]=j+17;s.r[j]=j+91;}
        s.fpr[31]=x;
        if(guest_calls(&s) || s.fpr[0]!=x || s.fpr[1]!=x+sign ||
           s.fpr[2]!=mag || s.fpr[3]!=mag+sign || s.fpr[31]!=x+sign) return 1;
        if(s.cr!=0x87654321u || s.lr!=0x4568 || s.xer!=0xabcdef01u) return 2;
        for(unsigned j=0;j<32;j++)
            if(s.r[j]!=j+91 || (j>=4 && j<31 && s.fpr[j]!=j+17)) return 3;
    }
    puts("PASS: 4114 scalar FPR vectors");
    return 0;
}
""")

    def test_lfdu_split_and_faults(self):
        # lfdu f3,-8(r3): equal register numbers, two independent files.
        native(emit(0xcc63fff8), r"""
int main(void) {
    u8 hi[]={0x7f,0xf0,0x00,0x01}, lo[]={0x80,0x00,0xfe,0xdc};
    PpcRegion rs[]={{hi,0x2000,4,PPC_READ},{lo,0x2004,4,PPC_READ}};
    State s={.regions=rs,.region_count=2};
    s.r[3]=0x2008;
    if(guest_calls(&s) || s.r[3]!=0x2000 || s.fpr[3]!=0x7ff000018000fedcull) return 1;
    for(unsigned k=0;k<4;k++) {
        rs[1].permissions=k==0?PPC_WRITE:PPC_READ;
        rs[0].permissions=k==1?PPC_WRITE:PPC_READ;
        rs[1].size=k==2?3:4;
        u32 base=k==3?0x200c:0x2008;
        s.r[3]=base; s.fpr[3]=0x1234;
        if(guest_calls(&s)!=-1 || s.r[3]!=base || s.fpr[3]!=0x1234) return 2;
    }
    return 0;
}
""")

    def test_reject_unsupported_forms(self):
        for op in (0xfc00f890, 0xfc20f850, 0xfc40fa10, 0xfc60f910):
            for bad in (op | 1, op | 0x10000):
                with self.subTest(word=hex(bad)), self.assertRaises(ValueError):
                    emit(bad)
        for bad in (0xcc600008, 0xfc00002a):
            with self.subTest(word=hex(bad)), self.assertRaises(ValueError):
                emit(bad)
