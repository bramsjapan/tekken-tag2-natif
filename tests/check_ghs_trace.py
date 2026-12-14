"""Replays and mutations for the serial lock used by a host probe."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]

class GhsTrace(unittest.TestCase):
    def test_trace_balanced_and_negative_mutations(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"check.c").write_text(r"""
#include "cafe_ghs_probe.h"
static const CafeGhsEdge edges[]={
    {CAFE_GHS_LOCK,7,7,1},{CAFE_GHS_LOCK,7,7,2},
    {CAFE_GHS_UNLOCK,7,7,1},{CAFE_GHS_UNLOCK,7,0,0},
};
int main(void){
    State state={0};state.r[3]=2;
    for(u32 mode=0;mode<5;mode++){
        CafeGhsProbe lock={0};
        CafeGhsTrace t={edges,4,0,0};
        if(cafe_ghs_trace_call(&t,&lock,&state,CAFE_GHS_LOCK,7)||
           cafe_ghs_trace_call(&t,&lock,&state,CAFE_GHS_LOCK,7))return 1;
        if(mode==4){
            if(cafe_ghs_trace_call(&t,&lock,&state,CAFE_GHS_UNLOCK,8)!=CAFE_GHS_BAD_TRACE||
               lock.depth!=2||cafe_ghs_trace_done(&t,&lock)!=CAFE_GHS_BAD_TRACE)return 6;
            continue;
        }
        if(cafe_ghs_trace_call(&t,&lock,&state,CAFE_GHS_UNLOCK,7))return 2;
        if(mode==1){
            if(cafe_ghs_trace_done(&t,&lock)!=CAFE_GHS_BAD_TRACE||lock.depth!=1||lock.owner!=7)return 3;
            continue;
        }
        if(mode==2){ /* accidental reinitialization between fragments */
            lock=(CafeGhsProbe){0};
            if(cafe_ghs_trace_call(&t,&lock,&state,CAFE_GHS_UNLOCK,7)!=CAFE_GHS_BAD_TRACE||
               cafe_ghs_trace_done(&t,&lock)!=CAFE_GHS_BAD_TRACE)return 4;
            continue;
        }
        if(mode==3){ /* reacquire before release */
            if(cafe_ghs_trace_call(&t,&lock,&state,CAFE_GHS_LOCK,7)!=CAFE_GHS_BAD_TRACE||
               lock.depth!=1||cafe_ghs_trace_done(&t,&lock)!=CAFE_GHS_BAD_TRACE)return 5;
            continue;
        }
        if(cafe_ghs_trace_call(&t,&lock,&state,CAFE_GHS_UNLOCK,7)||
           cafe_ghs_trace_done(&t,&lock)||state.r[3]!=2)return 7;
    }
    return 0;
}
""")
            subprocess.run(["cc","-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(root/"check.c"),"-o",str(root/"check")],check=True)
            subprocess.run([str(root/"check")],check=True)
