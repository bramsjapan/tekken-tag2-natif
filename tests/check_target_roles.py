"""Synthetic probes: a local jump label is not a callable address."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ppc_link import emit_sparse_functions, BLR, BCTR, BCTRL

def words(*v):return struct.pack(f">{len(v)}I",*v)
def mtctr(r):return 0x7c0903a6|(r<<21)

class TargetRoleTests(unittest.TestCase):
    def test_call_site_cannot_reach_other_known_function(self):
        funcs={
            0x1000:words(0x7d6802a6,mtctr(4),BCTRL,0x7d6803a6,BLR),
            0x1020:words(0x38630002,BLR),
            0x1030:words(0x38630004,BLR),
        }
        with self.assertRaisesRegex(ValueError,"unknown indirect call target"):
            emit_sparse_functions(funcs,0x1000,linked_call_targets={0x1008:[0x1040]})
        c=emit_sparse_functions(funcs,0x1000,linked_call_targets={0x1008:[0x1020]})
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"code.c").write_text(c)
            (root/"check.c").write_text(r"""
#include "ppc_state.h"
extern int guest_calls(State *);
int main(void) {
    State x={0};x.lr=0x8000;x.r[4]=0x1023;
    if(guest_calls(&x)||x.r[3]!=2||x.lr!=0x8000)return 1;
    x.r[4]=0x1030;
    if(guest_calls(&x)!=-3||x.r[3]!=2||x.lr!=0x100c)return 2;
    return 0;
}
""")
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"code.c"),str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)

    def test_role_boundaries_and_tail_trampoline_return(self):
        funcs={
            0x1000:words(0x7d6802a6,mtctr(4),BCTRL,0x7d6803a6,0x38a00009,BLR),
            0x1020:words(mtctr(6),BCTR,0x38630002,BLR),
            0x1030:words(0x38630004,BLR),
            0x1040:words(mtctr(6),BCTR),
        }
        local={0x1024:[0x1028]}
        with self.assertRaisesRegex(ValueError,"same function"):
            emit_sparse_functions(funcs,0x1000,local_jump_targets={0x1024:[0x1030]})
        with self.assertRaisesRegex(ValueError,"unused local"):
            emit_sparse_functions(funcs,0x1000,local_jump_targets={0x1024:[0x1028],0x1028:[0x102c]})
        c=emit_sparse_functions(funcs,0x1000,local_jump_targets=local)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"code.c").write_text(c)
            (root/"check.c").write_text(r"""
#include "ppc_state.h"
extern int guest_calls(State *);
static State fresh(u32 call,u32 jump) {
    State s={0};s.r[4]=call;s.r[6]=jump;s.lr=0x8000u;return s;
}
int main(void) {
    State s=fresh(0x102bu,0u);
    if(guest_calls(&s)!=-3 || s.r[5])return 1;
    s=fresh(0x1020u,0x102bu);
    if(guest_calls(&s)||s.r[3]!=2||s.r[5]!=9||s.lr!=0x8000)return 2;
    s=fresh(0x1020u,0x1030u);
    if(guest_calls(&s)!=-3||s.r[5])return 3;
    s=fresh(0x1040u,0x1030u);
    if(guest_calls(&s)||s.r[3]!=4||s.r[5]!=9||s.lr!=0x8000)return 4;
    s=fresh(0x1040u,0x1028u);
    if(guest_calls(&s)!=-3||s.r[5])return 5;
    return 0;
}
""")
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"code.c"),str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
