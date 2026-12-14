"""Synthetic coverage for packed writes, stack restore and guarded calls."""
from pathlib import Path
import os
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ppc_link import BLR, emit_sparse_functions

def words(*items):
    return struct.pack(f">{len(items)}I", *items)

class PackedProbe(unittest.TestCase):
    def test_packed_ops_and_blocked_call(self):
        def rot(rs,ra,sh,mb,me,rc=0):
            return 20<<26 | rs<<21 | ra<<16 | sh<<11 | mb<<6 | me<<1 | rc
        text=words(
            rot(4,5,8,28,3,1),                 # circular mask, record mode
            24<<26 | 5<<21 | 6<<16 | 0x1234,   # ori r6,r5,imm
            46<<26 | 30<<21 | 3<<16,           # lmw r30,0(r3)
            BLR,
        )
        guard=words(0x2c030000,0x40820008,0x48000015,BLR)
        c=emit_sparse_functions({0x1000:text},0x1000)
        with self.assertRaisesRegex(ValueError,"not a known function"):
            emit_sparse_functions({0x2000:guard},0x2000)
        with self.assertRaisesRegex(ValueError,"unused blocked"):
            emit_sparse_functions({0x2000:guard},0x2000,probe_blocked_calls={0x2004,0x2008})
        with self.assertRaisesRegex(ValueError,"overlaps"):
            emit_sparse_functions({0x1000:words(46<<26 | 30<<21 | 31<<16,BLR)},0x1000)
        g=emit_sparse_functions({0x2000:guard},0x2000,probe_blocked_calls={0x2008})
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"generated.c").write_text(c)
            (root/"guard.c").write_text(g.replace("int guest_calls(", "int guarded("))
            (root/"main.c").write_text(r'''
#include "ppc_state.h"
extern int guest_calls(State *);
extern int guarded(State *);
int main(void) {
    u8 mem[]={0x01,0x23,0x45,0x67,0x89,0xab,0xcd,0xef};
    State s={0};s.r[3]=0x9000u;s.r[4]=0x4480000bu;s.r[5]=0x01234567u;
    s.cr=0x01234567u;s.xer=0x80000000u;s.lr=0x678u;
    s.mem=mem;s.mem_base=0x9000u;s.mem_size=sizeof(mem);
    if(guest_calls(&s)||s.r[5]!=0x81234564u||s.r[6]!=0x81235774u||
       s.r[30]!=0x01234567u||s.r[31]!=0x89abcdefu||
       s.cr!=0x91234567u||s.xer!=0x80000000u) return 1;
    s.mem_size=4;s.r[30]=5u;s.r[31]=7u;
    if(guest_calls(&s)!=-1||s.r[30]!=5u||s.r[31]!=7u)return 2;
    if(guarded(&s)||s.lr!=0x678u)return 3;
    s.r[3]=0;
    if(guarded(&s)!=-8||s.lr!=0x200cu)return 4;
    return 0;
}
''')
            subprocess.run([os.environ.get("CC","cc"),"-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"generated.c"),str(root/"guard.c"),str(root/"main.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
