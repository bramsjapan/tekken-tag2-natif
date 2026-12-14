"""Store-byte uses the low byte, exact byte address, and permissions."""
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
from ppc_link import BLR, emit_sparse_functions

ROOT=Path(__file__).resolve().parents[1]

class StoreByte(unittest.TestCase):
    def test_exact_byte_and_no_write_without_permission(self):
        blob=struct.pack(">3I",38<<26|3<<21|4<<16|1,38<<26|3<<21|4<<16|3,BLR)
        c=emit_sparse_functions({0x1000:blob},0x1000)
        c+=r"""
int main(void){
   u8 mem[5]={0x44,0x55,0x66,0x77,0x88};
   PpcRegion rs[2]={{mem,0x2000,3,3},{mem+3,0x2003,1,1}};
   State s={0};s.r[3]=0x123456ab;s.r[4]=0x2000;s.cr=0x456789ab;s.xer=0xc1234567;
   s.regions=rs;s.region_count=2;
   if(guest_calls(&s)!=-1||mem[0]!=0x44||mem[1]!=0xab||mem[2]!=0x66||mem[3]!=0x77||mem[4]!=0x88||
      s.r[3]!=0x123456abu||s.r[4]!=0x2000||s.cr!=0x456789abu||s.xer!=0xc1234567)return 1;
   rs[1].permissions=3;
   if(guest_calls(&s)||mem[3]!=0xab||mem[4]!=0x88)return 2;
   s.region_count=0;s.mem=mem;s.mem_base=0x2000;s.mem_size=1;s.r[4]=0x1fff;
   if(guest_calls(&s)!=-1||mem[0]!=0xab||mem[1]!=0xab)return 3;
   return 0;
}
"""
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/"emit.c").write_text(c)
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"emit.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
