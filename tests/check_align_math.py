"""Synthetic reference vectors for guest alignment/size arithmetic."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ppc_link import emit_sparse_functions,BLR

class AlignMath(unittest.TestCase):
    def test_quotient_product_nor_and_zero_rejection(self):
        def x(d,a,b,op):return (31<<26)|(d<<21)|(a<<16)|(b<<11)|(op<<1)
        code=struct.pack(">4I",x(8,3,4,459),x(9,8,5,235),x(9,10,6,124),BLR)
        c=emit_sparse_functions({0x1000:code},0x1000)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"emit.c").write_text(c)
            (root/"check.c").write_text(r"""
#include "ppc_state.h"
extern int guest_calls(State *);
int main(void){
    State s={0};s.r[3]=0xffffffffu;s.r[4]=2;s.r[5]=4;s.r[6]=0x100;s.lr=0x4568;
    s.cr=0x12345678;s.xer=0xc1234567;
    if(guest_calls(&s)||s.r[8]!=0x7fffffffu||s.r[9]!=0xfffffffcu||s.r[10]!=3||
       s.cr!=0x12345678||s.xer!=0xc1234567)return 1;
    s.r[4]=0;s.r[8]=0x99;
    if(guest_calls(&s)!=-15||s.r[8]!=0x99||s.r[9]!=0xfffffffcu||s.r[10]!=3||
       s.cr!=0x12345678||s.xer!=0xc1234567)return 2;
    return 0;
}
""")
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"emit.c"),str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
