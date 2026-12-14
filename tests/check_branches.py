import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ppc_link import emit_calls, BLR

def words(*v): return struct.pack(f">{len(v)}I",*v)
def cmpi(r,n,field=0,signed=True): return ((11 if signed else 10)<<26)|(field<<23)|(r<<16)|(n&0xffff)
def bc(bo,bi,offset): return (16<<26)|(bo<<21)|(bi<<16)|(offset&0xfffc)

class BranchTests(unittest.TestCase):
    def test_native_signed_and_unsigned_branches(self):
        template="""
#include <stdint.h>
#include <stdio.h>
#include "ppc_state.h"
extern int guest_calls(State *s);
static int check(uint32_t x, uint32_t so) {
  State s={0}; s.lr=0x1234; s.cr=0xa713e952u; s.xer=so<<31; s.r[3]=x;
  /* Independent oracle: widen to int64 before converting from signed PPC32. */
  int64_t value=(int64_t)x-(x>=0x80000000u ? INT64_C(4294967296) : 0);
  uint32_t rel_signed=(value < -1 ? 8u : (value > -1 ? 4u : 2u)) | so;
  uint32_t rel_unsigned=(x < 0xffffu ? 8u : (x > 0xffffu ? 4u : 2u)) | so;
  uint32_t norm=0xa713e952u;
  uint32_t expect_cr=(norm & ~(0xf0000000u|0x000f0000u)) | (rel_signed<<28) | (rel_unsigned<<16);
  uint32_t expected=(value < -1 ? 103u : 109u)+(x==0xffffu ? 1u : 0u);
  return guest_calls(&s)==0 && s.r[4]==expected && s.r[3]==x &&
         s.cr==expect_cr && s.lr==0x1234 && s.xer==(so<<31);
}
int main(void) {
  uint32_t edges[]={0,1,0x7fffffffu,0x80000000u,0xfffffffeu,0xffffffffu,0xffff,0x10000};
  for(unsigned j=0;j<2;j++) {
    for(unsigned i=0;i<8;i++) if(!check(edges[i],j)) return 1;
    uint32_t x=71;
    for(unsigned i=0;i<2048;i++) { x=x*1664525u+1013904223u; if(!check(x,j)) return 2; }
  }
  puts("PASS: 4112 branch vectors, both signs, unsigned equality and CR/XER");
  return 0;
}
"""
        code=words(cmpi(3,-1),bc(12,0,12),0x3880006d,0x48000008,0x38800067,
                   cmpi(3,0xffff,3,False),bc(4,14,8),0x38840001,BLR)
        out=emit_calls(code,0x1000,{0x1000:len(code)},0x1000)
        self.assertIn("goto L_",out)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"generated.c").write_text(out)
            (root/"test.c").write_text(template)
            subprocess.run([os.environ.get("CC","cc"),"-std=c11","-I",str(ROOT),"-Wall","-Wextra","-Werror","-O2",
                            str(root/"generated.c"),str(root/"test.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)

    def test_invalid_branch_forms_fail_closed(self):
        cases=[(bc(12,2,-4),BLR),(bc(12,2,16),BLR),(bc(16,2,4),BLR),
               (bc(12,2,4)|1,BLR),(bc(12,2,4)|2,BLR),(cmpi(3,1)|(1<<21),BLR)]
        for instr in cases:
            with self.subTest(instr=instr),self.assertRaises(ValueError):
                emit_calls(words(*instr),0x1000,{0x1000:8},0x1000)

if __name__=="__main__":
    unittest.main()
