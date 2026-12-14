import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ppc_link import emit_sparse_functions,BLR

class BootHelpers(unittest.TestCase):
    def test_signed_bit_record_and_multiple_store(self):
        # stmw r30,0(r3); or. r5,r4,r4; beqlr; cmplw r5,r3; bgtlr; addi r6,0,9; blr.
        text=struct.pack(">7I",0xbfc30000,0x7c852379,0x4d820020,0x7c051840,0x4d810020,0x38c00009,BLR)
        c=emit_sparse_functions({0x1000:text},0x1000)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"generated.c").write_text(c)
            (root/"check.c").write_text(r"""
#include "ppc_state.h"
extern int guest_calls(State *);
int main(void) {
    u8 mem[8]={0};
    PpcRegion r={mem,0x2000,8,PPC_READ|PPC_WRITE};
    State s={0};s.r[3]=0x2000;s.lr=0x7890;s.regions=&r;s.region_count=1;s.r[30]=0x1234;s.r[31]=0x5678;
    if(guest_calls(&s)||s.r[6]||s.lr!=0x7890u||ppc_load_word(mem)!=0x1234||ppc_load_word(mem+4)!=0x5678)return 1;
    s.r[4]=0xffffffffu;
    if(guest_calls(&s)||s.r[6]||s.r[5]!=0xffffffffu)return 2;
    s.r[4]=1;
    if(guest_calls(&s)||s.r[6]!=9)return 3;
    r.size=4;s.r[30]=0;
    if(guest_calls(&s)!=-1||ppc_load_word(mem)!=0x1234)return 4;
    return 0;
}
""")
            subprocess.run([os.environ.get("CC","cc"),"-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"generated.c"),str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
if __name__=="__main__":
    unittest.main()
