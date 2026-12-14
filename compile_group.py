"""Generate C for a bounded, direct-call closure of an RPX analysis manifest."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
from ppc_link import emit_sparse_functions, U32
from rpx_image import MAX_RPX, RPX

MAX_MANIFEST = 256 * 1024 * 1024

def address(x):
    if not isinstance(x,str) or not x.startswith("0x") or not 1<=len(x[2:])<=8:
        raise ValueError("invalid hex guest address")
    digits=x[2:]
    if any(c not in "0123456789abcdefABCDEF" for c in digits):
        raise ValueError("invalid hex guest address")
    return int(digits,16)

def plan_closure(m, entry=None):
    if not isinstance(m,dict) or not isinstance(m.get("target"),dict) or not isinstance(m.get("functions"),list):
        raise ValueError("invalid analysis manifest")
    if entry is None:
        entry=address(m["target"].get("entry_point"))
    rows={}
    for f in m["functions"]:
        if not isinstance(f,dict) or not isinstance(f.get("callees"),list):
            raise ValueError("invalid manifest function record")
        start,end=address(f.get("start")),address(f.get("end"))
        if start in rows or not 0<=start<end<=U32+1 or (start|end)&3:
            raise ValueError("invalid or duplicate function range")
        rows[start]=(end,f["callees"])
    to_visit=[entry]
    seen={}
    size=0
    while to_visit:
        start=to_visit.pop()
        if start in seen:
            continue
        if start not in rows:
            raise ValueError(f"missing callee 0x{start:08x} in selected group")
        end,children=rows[start]
        size+=end-start
        if len(seen)>=32 or size>65536 or len(children)>32:
            raise ValueError("selected closure exceeds probe limit")
        seen[start]=(end,{address(child) for child in children})
        to_visit.extend(sorted(seen[start][1]-seen.keys(),reverse=True))
    ordered=sorted(seen.items())
    if any(b>c for (_,(b,_)),(c,_) in zip(ordered,ordered[1:])):
        raise ValueError("overlapping selected functions")
    return entry,seen

def compile_group(raw, manifest, entry=None):
    entry,group=plan_closure(manifest,entry)
    fingerprint=hashlib.sha256(raw).hexdigest()
    if manifest["target"].get("sha256")!=fingerprint:
        raise ValueError("manifest SHA-256 does not match RPX")
    image=RPX(raw)
    ti=image.index(".text")
    base=image.sections[ti].address
    text=image.section_data(ti)
    if any(not base<=a<b<=base+len(text) for a,(b,_) in group.items()):
        raise ValueError("selected group is outside .text")
    result, patched=image.report(apply_local=True,ranges=[(a,b) for a,(b,_) in group.items()])
    if image.selected_unresolved:
        at,why=image.selected_unresolved[0]
        raise ValueError(f"selected relocation at 0x{at:08x} remains unresolved ({why})")
    text=patched.get(".text",text)
    funcs={}
    for a,(b,claimed) in group.items():
        data=text[a-base:b-base]
        actual=set()
        for i,(insn,) in enumerate(struct.iter_unpack(">I",data)):
            if (insn&0xfc000003)==0x48000001:
                delta=((insn&0x03fffffc)^0x02000000)-0x02000000
                actual.add((a+i*4+delta)&U32)
        if actual!=claimed:
            raise ValueError(f"manifest call edges do not match relocated code in 0x{a:08x}")
        funcs[a]=data
    code=emit_sparse_functions(funcs,entry,permit_dynamic=False)
    return code,{"entry":hex(entry),"functions":len(group),"bytes":sum(map(len,funcs.values())),
                 "applied_selected_relocations":result["processed_local"]}

def read_bytes(path,maxlen):
    with path.open("rb") as f:
        data=f.read(maxlen+1)
    if len(data)>maxlen:
        raise ValueError("input exceeds offline probe limit")
    return data

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("rpx",type=Path)
    p.add_argument("manifest",type=Path)
    p.add_argument("--entry")
    args=p.parse_args()
    try:
        code,report=compile_group(read_bytes(args.rpx,MAX_RPX),
                                  json.loads(read_bytes(args.manifest,MAX_MANIFEST)),
                                  address(args.entry) if args.entry else None)
        print(json.dumps(report),file=sys.stderr)
        sys.stdout.write(code)
    except (OSError,ValueError) as err:
        p.exit(2,f"group: {err}\n")
if __name__=="__main__":
    main()
