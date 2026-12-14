"""One real native loop in a probe is allowed only with an explicit target and budget."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ppc_link import emit_sparse_functions, BCTRL

class BoundedCallbackTests(unittest.TestCase):
    def test_exact_callback_and_backedge(self):
        # mtctr r6; bctrl; add r3,r3,r5; cmpw r3,r4; blt -12; checkpoint
        code=struct.pack(">6I",0x7cc903a6,BCTRL,0x7c632a14,0x7c032000,0x4180fff4,0)
        target=0x2000
        with self.assertRaises(ValueError):
            emit_sparse_functions({0x1000:code},0x1000,checkpoint=True,checkpoint_stops={0x1014})
        c=emit_sparse_functions({0x1000:code},0x1000,checkpoint=True,checkpoint_stops={0x1014},
                                checkpoint_back_edges=True, checkpoint_indirect_calls={0x1004:(target,7)})
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"emit.c").write_text(c)
            (root/"check.c").write_text(r"""
#include "ppc_state.h"
extern int guest_calls(State *);
static unsigned calls;
int guest_import(State *s,u32 id){
    if(id!=7||s->lr!=0x1008u)return -9;
    ++calls;return 0;
}
static State fresh(u32 target,u32 budget){
    State s={0};s.r[3]=0xfffffffeu;s.r[4]=1;s.r[5]=1;s.r[6]=target;
    s.loop_budget=budget;s.lr=0x8000;return s;
}
int main(void){
    State s=fresh(0x2003u,2u);
    if(guest_calls(&s)!=1||calls!=3||s.r[3]!=1||s.loop_budget||s.lr!=0x1008)return 1;
    s=fresh(0x2004u,2u);calls=0;
    if(guest_calls(&s)!=-3||calls||s.lr!=0x1008u)return 2;
    s=fresh(0x2000u,1u);calls=0;
    if(guest_calls(&s)!=-2||calls!=2||s.r[3]!=0||s.loop_budget)return 3;
    return 0;
}
""")
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"emit.c"),str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
