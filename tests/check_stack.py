import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ppc_link import emit_calls, BLR

def words(*v): return struct.pack(f">{len(v)}I", *v)
def form(op, r, a, n): return (op<<26)|(r<<21)|(a<<16)|(n&0xffff)

class StackTests(unittest.TestCase):
    def native(self, code, lengths, harness):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"generated.c").write_text(emit_calls(code,0x1000,lengths,0x1000))
            (root/"test.c").write_text(harness)
            subprocess.run([os.environ.get("CC","cc"),"-std=c11","-I",str(ROOT),
                            "-Wall","-Wextra","-Werror","-O2",str(root/"generated.c"),
                            str(root/"test.c"),"-o",str(root/"test")],check=True)
            subprocess.run([str(root/"test")],check=True)

    def test_stack_frame_and_nested_depth(self):
        # Both caller and callee build a frame with stwu. LR is saved in memory.
        code=words(form(37,1,1,-16),0x7c0802a6,form(36,0,1,12),0x48000015,
                   form(32,0,1,12),0x7c0803a6,form(14,1,1,16),BLR,
                   form(37,1,1,-16),form(36,3,1,8),form(32,4,1,8),
                   form(14,3,4,9),form(14,1,1,16),BLR)
        self.native(code,{0x1000:32,0x1020:24},r"""
#include "ppc_state.h"
#include <stdio.h>
#include <string.h>
extern int guest_calls(State *);
static int trial(u32 value) {
  u8 backing[64]; memset(backing,0x5a,sizeof backing);
  State s={0}; s.mem=backing; s.mem_base=0x80000000u; s.mem_size=sizeof backing;
  s.r[1]=0x80000040u; s.r[3]=value; s.lr=0x41002008u;
  if (guest_calls(&s) || s.r[1]!=0x80000040u || s.lr!=0x41002008u ||
      s.r[3]!=value+9u || s.r[4]!=value) return 1;
  if (memcmp(backing+48, "\x80\x00\x00\x40",4) ||
      memcmp(backing+32, "\x80\x00\x00\x30",4) ||
      memcmp(backing+60, "\x41\x00\x20\x08",4)) return 2;
  for(unsigned i=0;i<64;i++)
    if(!(i>=32&&i<36) && !(i>=40&&i<44) && !(i>=48&&i<52) && i<60 && backing[i]!=0x5a) return 3;
  return 0;
}
int main(void) {
  u32 x=0;
  if(trial(x) || trial(0xffffffffu)) return 1;
  for(unsigned i=0;i<2048;i++) { x=x*1664525u+1013904223u; if(trial(x)) return 2; }
  puts("PASS: 2050 x86-64 nested-frame vectors");
  return 0;
}
""")

    def test_update_access_and_failures(self):
        self.native(words(form(33,4,3,4),BLR),{0x1000:8},r"""
#include "ppc_state.h"
extern int guest_calls(State *);
static int invalid(State s) {
  u32 before=s.r[3], previous=s.r[4];
  return guest_calls(&s)==-1 && s.r[3]==before && s.r[4]==previous;
}
int main(void) {
  u8 buf[]={0,0,0,0,0x12,0x34,0xab,0xcd};
  State s={0}; s.mem=buf; s.mem_base=0x1000; s.mem_size=sizeof buf;
  s.r[3]=0x1000;
  if(guest_calls(&s) || s.r[3]!=0x1004 || s.r[4]!=0x1234abcdu) return 1;
  if(!invalid(s)) return 2;
  s.r[3]=0x1001; if(!invalid(s)) return 3;
  s.r[3]=0x0ff8; if(!invalid(s)) return 4;
  s.mem_base=0xfffffffcu; s.r[3]=0xfffffff8u; if(!invalid(s)) return 5;
  s.mem=0; if(!invalid(s)) return 6;
  return 0;
}
""")

    def test_reject_invalid_update_form(self):
        for op, d, a in [(33,3,3),(33,4,0),(37,1,0)]:
            with self.subTest(op=op,d=d,a=a),self.assertRaises(ValueError):
                emit_calls(words(form(op,d,a,0),BLR),0x1000,{0x1000:8},0x1000)

if __name__=="__main__":
    unittest.main()
