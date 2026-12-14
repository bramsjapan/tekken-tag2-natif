"""Synthetic coverage for non-overflow negation and indexed stack writes."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ppc_link import emit_sparse_functions,BLR

class ArithmeticUpdate(unittest.TestCase):
    def test_neg_and_indexed_store_update(self):
        def words(*v):return struct.pack(f">{len(v)}I",*v)
        neg=0x7c0000d0|5<<21|4<<16|1
        store=0x7c00016e|3<<21|3<<16|5<<11
        for bad in (store&~(31<<16),neg|1<<10):
            with self.assertRaises(ValueError):
                emit_sparse_functions({0x1000:words(bad,BLR)},0x1000)
        code=emit_sparse_functions({0x1000:words(neg,store,BLR)},0x1000)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"emit.c").write_text(code)
            (root/"check.c").write_text(r"""
#include "ppc_state.h"
extern int guest_calls(State *);
int main(void){
    u8 mem[16]={0};PpcRegion reg={mem,0x2000,16,3};
    State s={0};s.r[3]=0x200cu;s.r[4]=8;s.lr=0x8040;s.xer=0x90000000;s.cr=0x02345678;
    s.regions=&reg;s.region_count=1;
    if(guest_calls(&s)||s.r[5]!=0xfffffff8u||s.r[3]!=0x2004||
       ppc_load_word(mem+4)!=0x200cu||s.cr!=0x92345678||s.xer!=0x90000000)return 1;
    s.r[3]=0x80002004u;s.r[4]=0x80000000u;
    if(guest_calls(&s)||s.r[5]!=0x80000000u||s.r[3]!=0x2004||
       ppc_load_word(mem+4)!=0x80002004u||s.cr!=0x92345678)return 2;
    reg.permissions=PPC_READ;s.r[3]=0x2004;s.r[4]=0;
    if(guest_calls(&s)!=-1||s.r[3]!=0x2004||ppc_load_word(mem+4)!=0x80002004u||
       s.cr!=0x32345678)return 3;
    return 0;
}
""")
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"emit.c"),str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
