"""Model tests for a serial Cafe initialization probe, not a thread scheduler."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]

class GhsProbe(unittest.TestCase):
    def test_owner_depth_and_neutral_argument_register(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"check.c").write_text(r"""
#include "cafe_ghs_probe.h"
int main(void){
    CafeGhsProbe lock={0};
    State s={0};s.r[3]=2;s.lr=0x8000;s.cr=0x88776655;s.xer=0x11223344;
    if(cafe_ghs_probe(&lock,&s,CAFE_GHS_UNLOCK,10)!=CAFE_GHS_INVALID)return 1;
    if(cafe_ghs_probe(&lock,&s,CAFE_GHS_LOCK,10)||lock.owner!=10||lock.depth!=1)return 2;
    s.r[3]=99;
    if(cafe_ghs_probe(&lock,&s,CAFE_GHS_LOCK,10)||lock.depth!=2||s.r[3]!=99)return 3;
    if(cafe_ghs_probe(&lock,&s,CAFE_GHS_LOCK,11)!=CAFE_GHS_BUSY||lock.depth!=2||
       cafe_ghs_probe(&lock,&s,CAFE_GHS_UNLOCK,11)!=CAFE_GHS_INVALID||lock.owner!=10)return 4;
    if(cafe_ghs_probe(&lock,&s,CAFE_GHS_UNLOCK,10)||lock.depth!=1||lock.owner!=10)return 5;
    if(cafe_ghs_probe(&lock,&s,CAFE_GHS_UNLOCK,10)||lock.depth||lock.owner)return 6;
    if(cafe_ghs_probe(&lock,&s,CAFE_GHS_LOCK,11)||lock.owner!=11||lock.depth!=1)return 7;
    lock.depth=~0u;
    if(cafe_ghs_probe(&lock,&s,CAFE_GHS_LOCK,11)!=CAFE_GHS_INVALID||lock.depth!=~0u||
       cafe_ghs_probe(&lock,&s,CAFE_GHS_LOCK,0)!=CAFE_GHS_INVALID||s.lr!=0x8000||
       s.cr!=0x88776655||s.xer!=0x11223344)return 8;
    return 0;
}
""")
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
