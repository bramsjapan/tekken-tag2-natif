import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ppc_link import emit_calls, BLR

def words(*v): return struct.pack(f">{len(v)}I", *v)
def form(op,r,a,n): return (op<<26)|(r<<21)|(a<<16)|(n&0xffff)
def bc(bo,bi,offset): return (16<<26)|(bo<<21)|(bi<<16)|(offset&0xfffc)

class SubstrateTests(unittest.TestCase):
    def native(self, code, harness):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"generated.c").write_text(emit_calls(code,0x1000,{0x1000:len(code)},0x1000))
            (root/"check.c").write_text(harness)
            subprocess.run([os.environ.get("CC","cc"),"-std=c11","-I",str(ROOT),
                            "-Wall","-Wextra","-Werror","-O2",str(root/"generated.c"),
                            str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)

    def test_loop_counter_and_budget(self):
        # mtctr r3; addi r4,r4,3; bdnz -4; mfctr r5; blr.
        code=words(0x7c6903a6,form(14,4,4,3),bc(16,0,-4),0x7ca902a6,BLR)
        self.native(code,r"""
#include "ppc_state.h"
#include <stdio.h>
extern int guest_calls(State *);
int main(void) {
    for(u32 n=1;n<=1024;n++) {
        State s={0}; s.r[3]=n; s.r[4]=0xfffffff0u; s.loop_budget=n-1;
        if(guest_calls(&s) || s.r[4]!=0xfffffff0u+3u*n || s.ctr || s.r[5] || s.loop_budget) return 1;
    }
    State s={0}; s.r[3]=0; s.loop_budget=2;
    if(guest_calls(&s)!=-2 || s.r[4]!=9 || s.ctr!=0xfffffffdu || s.loop_budget) return 2;
    puts("PASS: 1024 counted-loop vectors plus CTR wrap and back-edge budget");
    return 0;
}
""")

    def test_zero_taken_after_decrement(self):
        self.native(words(0x7c6903a6,bc(18,0,8),form(14,4,4,1),BLR),r"""
#include "ppc_state.h"
extern int guest_calls(State *);
int main(void) {
    State s={0}; s.r[3]=1;
    if(guest_calls(&s) || s.ctr || s.r[4]) return 1;
    s.r[3]=2;
    if(guest_calls(&s) || s.ctr!=1 || s.r[4]!=1) return 2;
    return 0;
}
""")

    def test_regions_permissions_and_holes(self):
        # Copy a word from segment pointed at by r3 to segment pointed at by r4.
        self.native(words(form(32,5,3,0),form(36,5,4,0),BLR),r"""
#include "ppc_state.h"
#include <string.h>
extern int guest_calls(State *);
int main(void) {
    u8 code[4]={0xff,0xff,0xff,0xff}, data[8]={0x12,0x34,0xab,0xcd}, stack[8]={0};
    PpcRegion r[]={{code,0x1000,4,PPC_READ},{data,0x2000,8,PPC_READ},{stack,0x3000,8,PPC_READ|PPC_WRITE}};
    State s={0}; s.regions=r; s.region_count=3; s.r[3]=0x2000; s.r[4]=0x3004;
    if(guest_calls(&s) || memcmp(data,stack+4,4)) return 1;
    s.r[4]=0x1000;
    if(guest_calls(&s)!=-1 || code[0]!=0xff || code[3]!=0xff) return 2;
    s.r[3]=0x2008; if(guest_calls(&s)!=-1) return 3;
    s.r[3]=0x2000; r[1].size=2; if(guest_calls(&s)!=-1) return 4;
    r[1].size=8; r[2].base=0x2004; if(guest_calls(&s)!=-1) return 5;
    r[2].base=0xfffffffcu; if(guest_calls(&s)!=-1) return 6;
    r[2].base=0x3000; r[2].permissions=PPC_WRITE; s.r[3]=0x3004;
    if(guest_calls(&s)!=-1) return 7;
    r[2].permissions=PPC_READ|PPC_WRITE; s.r[3]=0x2000; s.r[4]=0x3008;
    if(guest_calls(&s)!=-1) return 8;
    s.regions=0; if(guest_calls(&s)!=-1) return 9;
    if(guest_calls(0)!=-1) return 10;
    return 0;
}
""")

if __name__=="__main__":
    unittest.main()
