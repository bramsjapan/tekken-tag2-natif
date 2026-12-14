"""Read-only, offline analyzer for big-endian Wii U ELF32/RPX files.

No execution, dynamic linking, host address mapping or patched file output.
"""
from collections import Counter
from bisect import bisect_right
from dataclasses import dataclass
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zlib

from ppc_link import Reloc, apply_relocations, ADDR16_LO, ADDR16_HA, U32

IMPORTS, FILEINFO = 0x80000002, 0x80000004
PROGBITS, SYMTAB, STRTAB, RELA, NOBITS = 1, 2, 3, 4, 8
ALLOC, ZLIB = 2, 0x08000000
ABS = 0xfff1
MAX_SECTION = 128 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024
MAX_RPX = 128 * 1024 * 1024

@dataclass(frozen=True)
class Section:
    name_index: int
    kind: int
    flags: int
    address: int
    offset: int
    size: int
    link: int
    info: int
    align: int
    entry_size: int

@dataclass(frozen=True)
class Symbol:
    name_offset: int
    value: int
    size: int
    info: int
    other: int
    section: int

@dataclass(frozen=True)
class RelocationSite:
    address: int
    section: int  # RELA section index, not its target
    info: int
    addend: int
    width: int
    label: str
    value: int


class RPX:
    def __init__(self, raw: bytes):
        self.raw = raw
        self.cache = {}
        self.total = 0
        if not 52 <= len(raw) <= MAX_RPX or raw[:9] != b"\x7fELF\x01\x02\x01\xca\xfe":
            raise ValueError("not a supported big-endian ELF32")
        kind, machine, version = struct.unpack_from(">HHI", raw, 16)
        shoff = struct.unpack_from(">I", raw, 32)[0]
        ehsize, = struct.unpack_from(">H", raw, 40)
        stride, count, string_section = struct.unpack_from(">HHH", raw, 46)
        if (kind, machine, version, ehsize, stride) != (0xfe01, 20, 1, 52, 40):
            raise ValueError("not a supported RPX section/header layout")
        if not 0 < string_section < count <= 4096 or shoff < 52 or shoff + count*stride > len(raw):
            raise ValueError("invalid section table range")
        self.sections = [Section(*struct.unpack_from(">10I",raw,shoff+i*stride)) for i in range(count)]
        if self.sections[string_section].kind != STRTAB:
            raise ValueError("section names do not point to a string table")
        strings = self.section_data(string_section)
        self.names = [self.cstring(strings,s.name_index) for s in self.sections]
        entry, = struct.unpack_from(">I", raw, 24)
        if entry & 3 or not any(
            s.kind == PROGBITS and (s.flags & (ALLOC|4)) == (ALLOC|4) and
            s.address <= entry and entry - s.address + 4 <= self.expanded_size(i)
            for i,s in enumerate(self.sections)
        ):
            raise ValueError("entry is not in executable code")
        info_ids = [i for i,s in enumerate(self.sections) if s.kind == FILEINFO]
        if len(info_ids) != 1:
            raise ValueError("missing or duplicate Cafe file info")
        info = self.section_data(info_ids[0])
        if len(info) < 64 or info[:4] != b"\xca\xfe\x04\x02":
            raise ValueError("invalid Cafe file info")


    @staticmethod
    def cstring(data, offset):
        end = data.find(b"\0", offset) if 0 <= offset < len(data) else -1
        if end == -1 or end - offset > 4096:
            raise ValueError("invalid bounded string")
        return data[offset:end].decode("utf-8", errors="replace")

    def index(self, name):
        matches = [i for i,n in enumerate(self.names) if n==name]
        if len(matches) != 1:
            raise ValueError("section name is absent or ambiguous")
        return matches[0]

    def expanded_size(self, i):
        s=self.sections[i]
        if s.kind != NOBITS and s.offset+s.size > len(self.raw):
            raise ValueError("section exceeds input file")
        if s.flags & ZLIB:
            if s.size < 4 or s.kind == NOBITS:
                raise ValueError("invalid compressed section")
            return struct.unpack_from(">I", self.raw, s.offset)[0]
        return s.size

    def section_data(self, i):
        if i in self.cache:
            return self.cache[i]
        s=self.sections[i]
        size=self.expanded_size(i)
        if size > MAX_SECTION or self.total+size > MAX_TOTAL:
            raise ValueError("section exceeds memory budget")
        if s.kind == NOBITS:
            data=bytes(size)
        elif s.flags & ZLIB:
            d=zlib.decompressobj()
            try:
                data=d.decompress(self.raw[s.offset+4:s.offset+s.size],size+1)
            except zlib.error as exc:
                raise ValueError("invalid zlib section") from exc
            if len(data)!=size or not d.eof or d.unconsumed_tail or d.unused_data:
                raise ValueError("compressed section length or frame mismatch")
        else:
            data=self.raw[s.offset:s.offset+s.size]
        self.cache[i]=data
        self.total+=len(data)
        return data

    def symbol_class(self, s):
        if s.section==0:
            return "undefined"
        if s.section==ABS:
            return "absolute"
        if s.section>=len(self.sections):
            return "unsupported"
        section=self.sections[s.section]
        if section.kind==IMPORTS:
            return "import"
        if section.kind not in (PROGBITS,NOBITS) or not section.flags & ALLOC:
            return "unsupported"
        start=section.address
        end=start+self.expanded_size(s.section)
        if end>U32+1 or not start<=s.value<=end or s.value+s.size>end:
            return "out_of_range"
        return "local"

    def relocation_batch(self, ranges):
        """Scan once. Each selection independently checks its original bounds."""
        spans = list(ranges)
        if not spans or any(not 0 <= a < b <= U32 + 1 for a, b in spans):
            raise ValueError("invalid batch relocation ranges")

        # Keep only relevant 4 KiB address buckets. The supported 2/4-byte
        # writes are naturally aligned, so no write can straddle two buckets.
        def buckets(start, end):
            return range(start >> 12, ((end - 1) >> 12) + 1)

        pages = {n: [] for a, b in spans for n in buckets(a, b)}
        self.report(_pages=pages)

        def select(start, end):
            claimed = set()
            selected = []
            for n in buckets(start, end):
                for row in pages[n]:
                    addr = row.address
                    stop = addr + row.width
                    if stop <= start or addr >= end:
                        continue
                    if addr < start:
                        raise ValueError("relocation crosses selected function start")
                    if stop > end:
                        raise ValueError("relocation crosses selected function end")
                    for half in range(addr, stop, 2):
                        if half in claimed:
                            raise ValueError(f"overlapping relocations near {addr:#x}")
                        claimed.add(half)
                    selected.append(row)
            return selected

        return (select(a, b) for a, b in spans)

    def report(self, apply_local=False, ranges=None, *, _pages=None):
        if ranges is not None and not apply_local:
            raise ValueError("selected ranges require relocation")
        spans=sorted(ranges or ())
        if any(not 0<=a<b<=U32+1 for a,b in spans) or any(
            b>c for (_,b),(c,_) in zip(spans,spans[1:])
        ):
            raise ValueError("invalid selected relocation ranges")
        starts=[a for a,_ in spans]
        deferred=[]

        target_relocs={}
        claimed=set()
        by_class=Counter()
        by_module=Counter()
        by_type=Counter()
        types=(1,4,6,10)
        width2=(ADDR16_LO,ADDR16_HA)
        classes={}
        seen_targets=set()
        for i,s in enumerate(self.sections):
            if s.kind != RELA:
                continue
            if not (0<s.info<len(self.sections) and 0<s.link<len(self.sections)):
                raise ValueError("invalid RELA links")
            target=self.sections[s.info]
            if target.kind not in (PROGBITS,NOBITS) or not target.flags & ALLOC:
                raise ValueError("unexpected RELA destination")
            table=self.sections[s.link]
            data=self.section_data(i)
            syms=self.section_data(s.link)
            if table.kind!=SYMTAB or s.entry_size not in (0,12) or table.entry_size not in (0,16) or len(data)%12 or len(syms)%16:
                raise ValueError("invalid RELA or symbol table stride")
            count=len(syms)//16
            target_size=self.expanded_size(s.info)
            if target.address+target_size > U32+1:
                raise ValueError("guest section exceeds address space")
            seen_targets.add(s.info)
            for address,info,addend in struct.iter_unpack(">IIi",data):
                sym_index, kind=info>>8,info&255
                if sym_index>=count:
                    raise ValueError("invalid referenced symbol index")
                offset=address-target.address
                w=2 if kind in width2 else 4
                if kind not in types:
                    raise ValueError(f"relocation type {kind} is out of scope")
                if not 0<=offset<=target_size-w or address%w:
                    raise ValueError("relocation outside target or misaligned")
                chosen=apply_local and ranges is None
                if apply_local and ranges is not None:
                    j=bisect_right(starts,address)-1
                    if j>=0 and address<spans[j][1]:
                        if address+w>spans[j][1]:
                            raise ValueError("relocation crosses selected function end")
                        chosen=True
                    elif j+1<len(spans) and address+w>spans[j+1][0]:
                        raise ValueError("relocation crosses selected function start")
                if chosen:
                    # Halfword granularity detects exact and partial overlaps.
                    for half in range(address,address+w,2):
                        key=(s.info<<32)|half
                        if key in claimed:
                            raise ValueError("overlapping relocation, including deferred sites")
                        claimed.add(key)
                key=(s.link,sym_index)
                record=classes.get(key)
                if record is None:
                    sym=Symbol(*struct.unpack_from(">IIIBBH",syms,16*sym_index))
                    record=(self.symbol_class(sym),sym.value,sym.section)
                    classes[key]=record
                label,value,symbol_section=record
                if _pages is not None:
                    bucket = _pages.get(address >> 12)
                    if bucket is not None:
                        bucket.append(RelocationSite(address, i, info, addend, w, label, value))
                by_type[kind]+=1
                by_class[label]+=1
                if label=="import":
                    by_module[self.names[symbol_section]]+=1
                if chosen and label in ("local","absolute"):
                    target_relocs.setdefault(s.info,[]).append(Reloc(offset,kind,value,addend))
                elif chosen and ranges is not None:
                    deferred.append((address,label))
        self.selected_unresolved=tuple(deferred)
        patched={}
        if apply_local:
            for i,rs in target_relocs.items():
                target=self.sections[i]
                patched[self.names[i]]=apply_relocations(self.section_data(i),target.address,rs)
        summary={"relocations":sum(by_type.values()),"types":dict(by_type),
                 "symbol_classes":dict(by_class),"import_sites_by_section":dict(by_module),
                 "target_sections":sorted(self.names[i] for i in seen_targets),
                 "processed_local":sum(len(r) for r in target_relocs.values()),
                 "remaining_unapplied":sum(by_type.values())-sum(len(r) for r in target_relocs.values()),
                 "status":"partial, not executable"}
        return summary,patched

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rpx",type=Path)
    parser.add_argument("--apply-local",action="store_true",help="apply resolved entries in memory only, retaining the original guest layout")
    p=parser.parse_args()
    try:
        with p.rpx.open("rb") as f:
            raw=f.read(MAX_RPX+1)
        if len(raw)>MAX_RPX:
            raise ValueError("RPX file exceeds the read limit")
        r=RPX(raw)
        summary,_=r.report(apply_local=p.apply_local)
        summary.update({"rpx_sha256":hashlib.sha256(raw).hexdigest(),"original_modified":False})
        print(json.dumps(summary,indent=2,sort_keys=True))
    except (OSError,ValueError) as exc:
        parser.exit(2,f"RPX: {exc}\n")

if __name__=="__main__":
    main()
