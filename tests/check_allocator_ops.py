"""Synthetic reference vectors for allocator bitmap and address operations."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ppc_link import emit_sparse_functions,BLR

class AllocatorOps(unittest.TestCase):
    def test_logic_record_and_index_update(self):
        def x(d,a,b,op,rec=0):
            return (31<<26)|(d<<21)|(a<<16)|(b<<11)|(op<<1)|rec
        code=struct.pack(">4I",x(3,8,4,28,1),x(3,9,4,60,1),x(10,6,6,55),BLR)
        for word in (x(10,0,6,55),x(6,6,4,55)):
            with self.assertRaises(ValueError):
                emit_sparse_functions({0x1000:struct.pack(">2I",word,BLR)},0x1000)
        c=emit_sparse_functions({0x1000:code},0x1000)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"emit.c").write_text(c)
            (root/"check.c").write_text(r"""
#include "ppc_state.h"
extern int guest_calls(State *);
int main(void){
    u8 mem[8]={0,0,0,0,0xde,0xad,0xbe,0xef}; PpcRegion region={mem,0x2000,8,PPC_READ};
    State s={0};s.r[3]=0x80000003u;s.r[4]=0x80000001u;s.r[6]=0x1002u;
    s.lr=0x4568;s.cr=0x12345678;s.xer=0xc1234567;s.regions=&region;s.region_count=1;
    if(guest_calls(&s)||s.r[8]!=0x80000001u||s.r[9]!=2||s.r[10]!=0xdeadbeefu||
       s.r[6]!=0x2004u||s.cr!=0x52345678||s.xer!=0xc1234567)return 1;
    s.r[4]=s.r[3];s.r[6]=0x1004u;s.r[10]=0x2468;
    if(guest_calls(&s)!=-1||s.r[10]!=0x2468||s.r[6]!=0x1004u||
       s.r[9]||s.cr!=0x32345678)return 2;
    return 0;
}
""")
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"emit.c"),str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)

    def test_subtraction_records_wrapped_sign(self):
        blob=struct.pack(">2I",(31<<26)|(8<<21)|(3<<16)|(4<<11)|(40<<1)|1,BLR)
        c=emit_sparse_functions({0x1000:blob},0x1000)
        c+=r"""
int main(void){
   State s={0};s.r[3]=0x80000000u;s.r[4]=0;s.cr=0x12345678;s.xer=0xc1234567;
   if(guest_calls(&s)||s.r[8]!=0x80000000u||s.cr!=0x92345678u||s.xer!=0xc1234567u)return 1;
   s.r[4]=s.r[3];
   if(guest_calls(&s)||s.r[8]||s.cr!=0x32345678u||s.xer!=0xc1234567u)return 2;
   return 0;
}
"""
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"emit.c").write_text(c)
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"emit.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)

    def test_unconditional_back_edge_compiles_and_exhausts_budget(self):
        blob=struct.pack(">2I",0x48000000,BLR)
        c=emit_sparse_functions({0x1000:blob},0x1000,checkpoint=True,checkpoint_back_edges=True)
        c += "\nint main(void){ State s={0};s.loop_budget=2;return guest_calls(&s)!=-2||s.loop_budget; }\n"
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"emit.c").write_text(c)
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"emit.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
