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

def words(*v): return struct.pack(f">{len(v)}I", *v)

class EntryPrefixTests(unittest.TestCase):
    def test_checkpoint_bindings(self):
        src=emit_sparse_functions({0x1000:words(0x48000001,0x7c641b78,0x48000001)},
                                  0x1000,checkpoint=True,import_calls={0x1000:1,0x1008:2})
        self.assertIn("return 1;",src)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"generated.c").write_text(src)
            (root/"test.c").write_text(r"""
#include "cafe_start.h"
static u32 calls;
int guest_import(State *s,u32 id) {
    if (id!=++calls || s->lr!=(id==1 ? 0x1004u : 0x100cu)) return -7;
    return cafe_boot_import(s,id,0x2000u);
}
extern int guest_calls(State *s);
int main(void) {
    u8 t[4]={0}; PpcRegion r={t,0x2000,4,PPC_READ};
    State s={0}; s.regions=&r; s.region_count=1;
    if(guest_calls(&s)!=1 || calls!=2 || s.r[4]!=0x2000u || s.r[3]!=0) return 1;
    if(cafe_boot_import(&s,3,0x2000u)!=-6) return 2;
    if(cafe_boot_import(&s,1,0x4000u)!=-5) return 3;
    return 0;
}
""")
            subprocess.run([os.environ.get("CC","cc"),"-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"generated.c"),str(root/"test.c"),"-o",str(root/"test")],check=True)
            subprocess.run([str(root/"test")],check=True)

    def test_unbound_unused_and_branch(self):
        for body,hooks in [(words(0x48000001),{}),(words(0x38630000),{0x1000:1}),
                           (words(0x48000008),{}),(words(0x4e800020,0x38630000),{})]:
            with self.assertRaises(ValueError):
                emit_sparse_functions({0x1000:body},0x1000,checkpoint=True,import_calls=hooks)

if __name__=="__main__":
    unittest.main()
