import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ppc_link import emit_sparse_functions

def words(*v):return struct.pack(f">{len(v)}I",*v)
def form(op,r,a,n): return (op<<26)|(r<<21)|(a<<16)|(n&0xffff)

class BootPaths(unittest.TestCase):
    def test_branch_taken_and_unbound_path(self):
        # If addic. wraps, CR0.EQ takes the forward branch over the missing path.
        # addis must not modify CR or XER. Test both outcomes and a branch to the checkpoint.
        code=words(form(15,6,0,0xfeed),form(13,3,3,1),0x41820008,0xffffffff,0x48000004)
        s=emit_sparse_functions({0x1000:code},0x1000,checkpoint=True,checkpoint_skips=[0x100c])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"generated.c").write_text(s)
            (root/"test.c").write_text(r"""
#include "ppc_state.h"
extern int guest_calls(State *s);
int main(void) {
    State s={0}; s.xer=0xc0000000u; s.r[3]=0xffffffffu; s.cr=0x00a12345;
    if(guest_calls(&s)!=1 || s.r[6]!=0xfeed0000u || s.r[3] ||
       s.cr!=0x30a12345u || s.xer!=0xe0000000u) return 1;
    s.r[3]=5;
    if(guest_calls(&s)!=-8 || s.r[3]!=6 || s.cr!=0x50a12345u || s.xer!=0xc0000000u) return 2;
    return 0;
}
""")
            subprocess.run([os.environ.get("CC","cc"),"-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"generated.c"),str(root/"test.c"),"-o",str(root/"test")],check=True)
            subprocess.run([str(root/"test")],check=True)

    def test_skips_are_explicit(self):
        with self.assertRaisesRegex(ValueError,"unused checkpoint skip"):
            emit_sparse_functions({0x1000:words(0x38630000)},0x1000,
                                  checkpoint=True,checkpoint_skips=[0x1004])
if __name__=="__main__":
    unittest.main()
