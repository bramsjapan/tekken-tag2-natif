#!/usr/bin/env python3
"""Minimal standalone PPC32 -> C test translator; input is a synthetic fixture only."""
import struct
import sys
from pathlib import Path

def s16(v):
    return v - 65536 if v & 0x8000 else v

def translate(code):
    if not 0 < len(code) <= 4096 or len(code) % 4:
        raise ValueError("Invalid fixture size")
    words = [w for (w,) in struct.iter_unpack(">I", code)]
    if words[-1] != 0x4e800020 or 0x4e800020 in words[:-1]:
        raise ValueError("Only a straight-line function ending in blr is supported")
    lines = []
    uses_memory = False
    for i, w in enumerate(words):
        op, d, a, b = w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31
        imm = w & 0xffff
        base = f"r[{a}]" if a else "0u"
        if op == 14:
            lines.append(f"  r[{d}] = {base} + (u32){s16(imm)};")
        elif op == 32:
            uses_memory = True
            lines.append(f"  u32 addr{i} = {base} + (u32){s16(imm)};")
            lines.append(f"  if (size < 4u || addr{i} > size - 4u || (addr{i} & 3u)) return -1;")
            lines.append(f"  r[{d}] = load_be(mem + addr{i});")
        elif (w & 0xfc0007ff) == 0x7c000214:
            lines.append(f"  r[{d}] = r[{a}] + r[{b}];")
        elif w == 0x4e800020:
            lines.append("  return 0;")
        else:
            raise ValueError(f"Unsupported instruction at +0x{i*4:x}: 0x{w:08x}")
    header = ["typedef unsigned int u32;", "typedef unsigned char u8;",
              "_Static_assert(sizeof(u32) == 4, \"u32\");"]
    if uses_memory:
        header += ["static u32 load_be(const u8 *p) {",
                   "  return ((u32)p[0]<<24)|((u32)p[1]<<16)|((u32)p[2]<<8)|p[3];", "}"]
    header += ["int guest(u32 *r, const u8 *mem, u32 size) {", "  (void)mem; (void)size;"]
    return "\n".join(header + lines + ["}",""])

if __name__ == "__main__":
    try:
        sys.stdout.write(translate(Path(sys.argv[1]).read_bytes()))
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))

