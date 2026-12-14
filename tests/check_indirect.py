import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ppc_link import emit_calls, BLR, BCTR, BCTRL

def words(*v): return struct.pack(f">{len(v)}I", *v)
def form(op,r,a,n): return (op<<26)|(r<<21)|(a<<16)|(n&0xffff)
def mtctr(r): return 0x7c0903a6|(r<<21)

class IndirectTests(unittest.TestCase):
    def native(self, code, ranges, harness):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=emit_calls(code,0x1000,ranges,0x1000)
            self.assertIn("switch (target & 0xfffffffcu)",source)
            (root/"generated.c").write_text(source)
            (root/"check.c").write_text(harness)
            subprocess.run([os.environ.get("CC","cc"),"-std=c11","-I",str(ROOT),
                            "-Wall","-Wextra","-Werror","-O2",str(root/"generated.c"),
                            str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
    def test_function_pointer_table(self):
        # Read a pointer from guest memory, then call the resolved native function.
        # r11 saves the caller LR, and r5 reports the LR seen by the callee.
        code=words(0x7d6802a6,form(32,12,4,0),mtctr(12),BCTRL,0x7d6803a6,
                   form(14,3,3,1),BLR,0,
                   0x7ca802a6,form(14,3,3,7),BLR,0,
                   0x7ca802a6,form(14,3,3,-4),BLR)
        self.native(code,{0x1000:28,0x1020:12,0x1030:12},r"""
#include "ppc_state.h"
#include <stdio.h>
extern int guest_calls(State *);
int main(void) {
    u8 table[]={0,0,0x10,0x23,0,0,0x10,0x30,0,0,0x10,0x24,0,0,0x20,0};
    PpcRegion addr_table={table,0x2000,sizeof table,PPC_READ};
    u32 value=0xfffffffdu;
    for(u32 i=0;i<2048;i++) {
        State s={0}; s.lr=0x80000000u; s.region_count=1; s.regions=&addr_table;
        s.r[3]=value; s.r[4]=0x2000+4*(i&1u);
        if(guest_calls(&s) || s.lr!=0x80000000u || s.r[5]!=0x1010u ||
           s.r[3]!=value+((i&1u)?(u32)-3:8u)) return 1;
        value=value*1664525u+1013904223u;
    }
    for(u32 i=0;i<2;i++) {
        State s={0}; s.lr=0x80000000u; s.region_count=1; s.regions=&addr_table;
        s.r[4]=0x2008+4*i;
        if(guest_calls(&s)!=-3) return 2;
    }
    puts("PASS: 2048 function-pointer vectors, low CTR bits, LR, unknown and interior targets");
    return 0;
}
""")

    def test_tail_and_bounded_cycle(self):
        code=words(mtctr(4),BCTR,form(14,3,3,11),BLR)
        self.native(code,{0x1000:8,0x1008:8},r"""
#include "ppc_state.h"
extern int guest_calls(State *);
int main(void) {
    State s={0}; s.lr=0x80001234u; s.r[4]=0x1008u; s.r[3]=100;
    if(guest_calls(&s) || s.r[3]!=111 || s.lr!=0x80001234u) return 1;
    s.r[4]=0x1000u; if(guest_calls(&s)!=-4 || s.lr!=0x80001234u) return 2;
    return 0;
}
""")

    def test_reject_unsupported_register_branch_forms(self):
        for code in (words(BCTR,BLR),words(BCTRL),words(0x4d820420,BLR)):
            with self.assertRaises(ValueError):
                emit_calls(code,0x1000,{0x1000:len(code)},0x1000)

if __name__=="__main__":
    unittest.main()
