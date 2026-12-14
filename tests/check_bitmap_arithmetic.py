"""Synthetic reference vectors for the integer heap setup instructions."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ppc_link import emit_sparse_functions,BLR

class BitmapArithmetic(unittest.TestCase):
    def test_count_subtract_shift_and_store(self):
        def x(d,a,b,op):return (31<<26)|(d<<21)|(a<<16)|(b<<11)|(op<<1)
        code=struct.pack(">7I",x(3,6,0,26),8<<26|7<<21|6<<16|31,
                         x(8,9,4,24),x(13,14,4,536),x(11,10,3,40),x(9,5,12,151),BLR)
        c=emit_sparse_functions({0x1000:code},0x1000)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"emit.c").write_text(c)
            (root/"check.c").write_text(r"""
#include "ppc_state.h"
extern int guest_calls(State *);
int main(void){
    const u32 n[]={0,1,7,0x80000000u},shift[]={0,31,32,63,64,127};
    const u32 nz[]={32,31,29,0},cl[]={0xffffffffu,0,2,31};
    const u32 ans[]={3,0x80000000u,0,0,3,0},right[]={0x80000000u,1,0,0,0x80000000u,0};
    for(u32 i=0;i<4;i++)for(u32 j=0;j<6;j++){
        u8 mem[8]={0};PpcRegion region={mem,0x2000,8,3};
        State s={0};s.r[3]=n[i];s.r[4]=shift[j];s.r[5]=0x2000;s.r[8]=3;
        s.r[13]=0x80000000u;s.r[10]=0x40;s.r[12]=4;s.lr=0x4568;s.cr=0x98765432;s.xer=0xc0abcdefu;
        s.region_count=1;s.regions=&region;
        if(guest_calls(&s)||s.r[6]!=nz[i]||s.r[7]!=cl[i]||s.r[9]!=ans[j]||
           s.r[14]!=right[j]||s.r[11]!=n[i]-0x40u||s.r[5]!=0x2000||ppc_load_word(mem)||
           ppc_load_word(mem+4)!=ans[j]||s.cr!=0x98765432||
           s.xer!=(i?0xe0abcdefu:0xc0abcdefu))return 1;
    }
    return 0;
}
""")
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"emit.c"),str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
