"""Synthetic tests for the bounded guest-memory arena, not the Wii U allocator."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]

class HeapProbe(unittest.TestCase):
    def test_alignment_mapping_exhaustion_and_free(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"check.c").write_text(r"""
#include "cafe_heap_probe.h"
int main(void){
    u8 mem[256]={0};
    PpcRegion r={mem,0x1004,256,PPC_READ|PPC_WRITE};
    State s={0};s.regions=&r;s.region_count=1;s.lr=0x8000;
    CafeHeapProbe h={.base=0x1004,.size=256};
    s.r[3]=204;s.r[4]=8;
    if(cafe_heap_alloc(&h,&s)||s.r[3]!=0x1008||s.lr!=0x8000)return 1;
    u32 a=s.r[3];
    u8 *p=ppc_word(&s,a,PPC_WRITE);
    if(!p||p!=mem+4)return 2;
    ppc_store_word(p,0x12345678);
    s.r[3]=16;s.r[4]=16;
    if(cafe_heap_alloc(&h,&s)||s.r[3]!=0x10e0||ppc_load_word(p)!=0x12345678)return 3;
    u32 b=s.r[3];
    s.r[3]=32;s.r[4]=8;
    if(cafe_heap_alloc(&h,&s)||s.r[3])return 4;
    s.r[3]=a+4u;if(cafe_heap_free(&h,&s)!=CAFE_HEAP_INVALID||s.r[3]!=a+4u)return 5;
    s.r[3]=a;if(cafe_heap_free(&h,&s)||cafe_heap_free(&h,&s)!=CAFE_HEAP_INVALID)return 6;
    s.r[3]=64;s.r[4]=32;if(cafe_heap_alloc(&h,&s)||s.r[3]!=0x1020)return 7;
    s.r[3]=5;s.r[4]=3;if(cafe_heap_alloc(&h,&s)!=CAFE_HEAP_INVALID||s.r[3]!=5)return 8;
    s.r[4]=0xfffffff8u;if(cafe_heap_alloc(&h,&s)!=CAFE_HEAP_INVALID||s.r[3]!=5)return 9;
    s.r[3]=b;r.permissions=PPC_READ;
    if(cafe_heap_free(&h,&s)!=CAFE_HEAP_INVALID)return 10;
    r.permissions=PPC_READ|PPC_WRITE;r.size=200;
    if(cafe_heap_free(&h,&s)!=CAFE_HEAP_INVALID)return 11;
    r.size=256;if(cafe_heap_free(&h,&s))return 12;
    CafeHeapProbe end={.base=0xfffffff0u,.size=16};
    r.base=end.base;r.size=end.size;s.r[3]=16;s.r[4]=16;
    if(cafe_heap_alloc(&end,&s)||s.r[3]!=0xfffffff0u)return 13;
    s.r[3]=1;s.r[4]=1;
    if(cafe_heap_alloc(&end,&s)||s.r[3])return 14;
    return 0;
}
""")
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
