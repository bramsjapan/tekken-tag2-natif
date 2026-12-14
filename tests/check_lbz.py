"""One-byte load does not sign-extend or require word alignment."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from ppc_link import BLR, emit_sparse_functions

ROOT=Path(__file__).resolve().parents[1]

class LoadByte(unittest.TestCase):
    def test_exact_byte_zero_extended_and_rejected_without_read(self):
        blob=struct.pack(">3I",34<<26|5<<21|4<<16|1,34<<26|6<<21|5<<16|2,BLR)
        c=emit_sparse_functions({0x1000:blob},0x1000)+r"""
int main(void){
    u8 mem[]={0xf4,0xab};PpcRegion rs[]={{mem+1,0xf6,1,PPC_WRITE},{mem,0x2001,1,PPC_READ}};
    State s={0};s.r[4]=0x2000;s.r[6]=0x77777777u;s.cr=0x13572468u;s.xer=0xc1234567;
    s.regions=rs;s.region_count=2;
    if(guest_calls(&s)!=-1||s.r[5]!=0xf4||s.r[6]!=0x77777777u||s.r[4]!=0x2000||
        s.cr!=0x13572468||s.xer!=0xc1234567||mem[0]!=0xf4||mem[1]!=0xab)return 1;
    rs[0].permissions=PPC_READ;
    if(guest_calls(&s)||s.r[6]!=0xab)return 2;
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/"emit.c").write_text(c)
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"emit.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
