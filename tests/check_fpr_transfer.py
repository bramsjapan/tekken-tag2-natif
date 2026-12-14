"""Opaque FPR loads/stores; no host floating-point conversion."""
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
from ppc_link import BLR, emit_sparse_functions

ROOT=Path(__file__).resolve().parents[1]

class FprTransfer(unittest.TestCase):
    def test_bits_alignment_big_endian_and_atomic_update(self):
        def d(op,fr,ra,imm):return op<<26|fr<<21|ra<<16|(imm&0xffff)
        code=struct.pack(">4I",d(50,13,3,8),d(55,13,4,-8),d(54,0,4,8),BLR)
        with self.assertRaises(ValueError):
            emit_sparse_functions({0x1000:struct.pack(">2I",d(55,0,0,0),BLR)},0x1000)
        c=emit_sparse_functions({0x1000:code},0x1000)
        c+=r"""
int main(void){
   u8 src[16]={0},dst[16]={0};
   PpcRegion rs[]={{src,0x2000,16,PPC_READ},{dst,0x3000,4,3},
                   {dst+4,0x3004,4,PPC_READ},{dst+8,0x3008,8,3}};
   ppc_store_word(src+8,0x7ff00000u); ppc_store_word(src+12,0x0000cafeu);
   State s={0};s.r[3]=0x2000;s.r[4]=0x3008;s.fpr[0]=0x8000000000000000ull;
   s.fpr[12]=0x1234;s.fpr[13]=0xcafe;s.lr=0x4568;s.cr=0x98765432;s.xer=0xc0abcdefu;
   s.regions=rs;s.region_count=sizeof(rs)/sizeof(rs[0]);
   if(guest_calls(&s)!=-1||s.fpr[13]!=0x7ff000000000cafeull||ppc_load_word(dst)||
      ppc_load_word(dst+4)||s.r[4]!=0x3008||ppc_load_word(dst+8))return 1;
   rs[2].permissions=3;
   if(guest_calls(&s)||s.r[4]!=0x3000||ppc_load_word(dst)!=0x7ff00000u||
      ppc_load_word(dst+4)!=0xcafe||ppc_load_word(dst+8)!=0x80000000u||ppc_load_word(dst+12)||
      s.fpr[12]!=0x1234||s.fpr[0]!=0x8000000000000000ull||s.cr!=0x98765432||s.xer!=0xc0abcdefu)return 2;
   s.r[3]=0x2004;s.fpr[13]=0x1122;
   if(guest_calls(&s)!=-1||s.fpr[13]!=0x1122||s.r[4]!=0x3000)return 3;
   s.r[3]=0x2000;rs[0].size=12;
   if(guest_calls(&s)!=-1||s.fpr[13]!=0x1122||s.r[4]!=0x3000)return 4;
   return 0;
}
"""
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/"emit.c").write_text(c)
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"emit.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
