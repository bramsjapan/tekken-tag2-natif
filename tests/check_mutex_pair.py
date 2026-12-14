"""One-owner/no-waiter mutex checkpoint, not a scheduler test."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]

class MutexPair(unittest.TestCase):
    def test_guest_state_and_failure_atomicity(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            test=root/"test.c"
            test.write_text(r"""
#include "cafe_mutex_probe.h"
#include <string.h>
int main(void){
    enum { M=0x2000, T=0x4000, Q=0x37c };
    u8 mutex[48],thread[0x38c]={0},old[48],told[sizeof thread];
    memset(mutex,0xa5,sizeof mutex);
    PpcRegion rs[]={{mutex,M,sizeof mutex,3},{thread,T,sizeof thread,3}};
    State s={0};s.r[3]=M;s.r[4]=0xcafeu;s.lr=0xbeefu;s.cr=0x12345678;s.regions=rs;s.region_count=2;
    if(cafe_mutex_init_probe(&s)||cafe_mutex_pair_probe(&s,T,1))return 1;
    if(ppc_load_word(mutex+28)!=T||ppc_load_word(mutex+32)!=1||
       ppc_load_word(mutex+36)||ppc_load_word(mutex+40)||
       ppc_load_word(thread+Q)!=M||ppc_load_word(thread+Q+4)!=M||
       ppc_load_word(mutex+8)!=0xa5a5a5a5u||ppc_load_word(mutex+24)!=0xa5a5a5a5u||
       ppc_load_word(mutex+44)!=0xa5a5a5a5u)return 2;
    if(cafe_mutex_pair_probe(&s,T,1)||ppc_load_word(mutex+32)!=2||
       cafe_mutex_pair_probe(&s,T,0)||ppc_load_word(mutex+32)!=1)return 3;
    memcpy(old,mutex,sizeof mutex);memcpy(told,thread,sizeof thread);
    if(!cafe_mutex_pair_probe(&s,T+4,0)||memcmp(old,mutex,sizeof mutex)||
       memcmp(told,thread,sizeof thread))return 4;
    ppc_store_word(mutex+12,0x5000u);memcpy(old,mutex,sizeof mutex);
    if(!cafe_mutex_pair_probe(&s,T,0)||memcmp(old,mutex,sizeof mutex)||
       memcmp(told,thread,sizeof thread))return 5;
    ppc_store_word(mutex+12,0);
    if(cafe_mutex_pair_probe(&s,T,0)||ppc_load_word(mutex+28)||
       ppc_load_word(mutex+32)||ppc_load_word(thread+Q)||ppc_load_word(thread+Q+4)||
       s.r[3]!=M||s.r[4]!=0xcafeu||s.lr!=0xbeefu||s.cr!=0x12345678)return 6;
    if(!cafe_mutex_pair_probe(&s,T,0))return 7;
    ppc_store_word(thread+Q+4,0x2400);memcpy(old,mutex,sizeof mutex);memcpy(told,thread,sizeof thread);
    if(!cafe_mutex_pair_probe(&s,T,1)||memcmp(old,mutex,sizeof mutex)||
       memcmp(told,thread,sizeof thread))return 8;
    ppc_store_word(thread+Q+4,0);rs[1].size=Q+4;memcpy(told,thread,sizeof thread);
    if(!cafe_mutex_pair_probe(&s,T,1)||memcmp(old,mutex,sizeof mutex)||
       memcmp(told,thread,sizeof thread))return 9;
    return 0;
}
""")
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(test),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
