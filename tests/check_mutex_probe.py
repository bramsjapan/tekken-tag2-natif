"""Common OSMutex initialization fields, not Wii U thread scheduling."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]

class MutexProbe(unittest.TestCase):
    def test_confirmed_words_unknown_offsets_and_checked_extent(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"check.c").write_text(r"""
#include "cafe_mutex_probe.h"
#include <string.h>
int main(void){
    const u32 m=0x10203044u;
    u8 mem[76], before[76];
    PpcRegion r={mem,0x10203034u,sizeof mem,3};
    State s={0};s.r[3]=m;s.r[4]=0x12345678;s.lr=0x8000;s.regions=&r;s.region_count=1;
    for(u32 j=0;j<2;++j){
        memset(mem,0xc3,16);memset(mem+16,j?0x5a:0xa5,44);memset(mem+60,0x3c,16);
        memcpy(before,mem,sizeof mem);
        if(cafe_mutex_init_probe(&s)||s.r[3]!=m||s.r[4]!=0x12345678||s.lr!=0x8000)return 1;
        u8 *o=mem+16;
        if(ppc_load_word(o)!=0x6d557458u||ppc_load_word(o+4)||ppc_load_word(o+12)||
           ppc_load_word(o+16)||ppc_load_word(o+20)!=m||ppc_load_word(o+28)||ppc_load_word(o+32))return 2;
        if(memcmp(mem,before,16)||memcmp(mem+60,before+60,16)||
           memcmp(o+8,before+24,4)||memcmp(o+24,before+40,4)||memcmp(o+36,before+52,8))return 3;
    }
    memset(mem,0xa5,sizeof mem);memcpy(before,mem,sizeof mem);
    r.bytes=mem+16;r.base=m;r.size=43;
    if(cafe_mutex_init_probe(&s)!=CAFE_MUTEX_INVALID||memcmp(mem,before,sizeof mem))return 4;
    r.size=44;r.permissions=PPC_READ;
    if(cafe_mutex_init_probe(&s)!=CAFE_MUTEX_INVALID||memcmp(mem,before,sizeof mem))return 5;
    r.permissions=3;s.r[3]=m+1;
    if(cafe_mutex_init_probe(&s)!=CAFE_MUTEX_INVALID||memcmp(mem,before,sizeof mem))return 6;
    s.r[3]=m;
    if(cafe_mutex_init_probe(&s)||ppc_load_word(mem+36)!=m||memcmp(mem+60,before+60,16))return 7;
    return 0;
}
""")
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
