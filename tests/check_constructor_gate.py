import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ppc_link import emit_sparse_functions,BLR,BCTRL

def words(*v):return struct.pack(f">{len(v)}I",*v)
def form(op,r,a,n):return (op<<26)|(r<<21)|(a<<16)|(n&0xffff)
def rl(r,d,sh,mb,me):return (21<<26)|(r<<21)|(d<<16)|(sh<<11)|(mb<<6)|(me<<1)

class GateTests(unittest.TestCase):
    def test_native_gate_and_memory_bounds(self):
        # If flag != 0, return; otherwise use a scaled table index and stop before its call.
        code=words(form(32,7,3,0),form(11,0,7,0),0x40820018,
                   rl(5,6,2,0,29),0x7d04302e,0x7d0903a6,form(36,8,3,0),BCTRL,BLR)
        out=emit_sparse_functions({0x1000:code},0x1000,checkpoint=True,checkpoint_stops=[0x101c])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"generated.c").write_text(out)
            (root/"test.c").write_text(r"""
#include "ppc_state.h"
extern int guest_calls(State *);
int main(void){
   u8 flag[4]={0},table[8]={0x12,0,0,0,0x23,0,0,4};
   PpcRegion rs[]={{flag,0x2000,4,PPC_READ|PPC_WRITE},{table,0x2200,8,PPC_READ}};
   State s={0}; s.regions=rs;s.region_count=2;s.lr=0x7890;s.r[3]=0x2000;s.r[4]=0x2200;s.r[5]=1;
   if(guest_calls(&s)!=1 || s.ctr!=0x23000004u || ppc_load_word(flag)!=s.ctr) return 1;
   s.ctr=0;if(guest_calls(&s)!=0 || s.ctr!=0 || s.lr!=0x7890u) return 2;
   ppc_store_word(flag,0);s.r[5]=2;
   if(guest_calls(&s)!=-1 || ppc_load_word(flag)!=0) return 3;
   return 0;
}
""")
            subprocess.run([os.environ.get("CC","cc"),"-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"generated.c"),str(root/"test.c"),"-o",str(root/"test")],check=True)
            subprocess.run([str(root/"test")],check=True)

    def test_mask_wrap_and_unmatched_checkpoint(self):
        expr=emit_sparse_functions({0x1000:words(rl(3,3,0,28,3),BLR)},0x1000)
        self.assertIn("0xf000000fu",expr)
        with self.assertRaisesRegex(ValueError,"unused checkpoint stop"):
            emit_sparse_functions({0x1000:words(BLR)},0x1000,checkpoint=True,checkpoint_stops=[0x1004])
if __name__=="__main__":
    unittest.main()
