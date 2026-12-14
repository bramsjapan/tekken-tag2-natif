#!/bin/sh
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
python3 - "$tmp/input.ppc" <<'PY'
import struct
import sys
from pathlib import Path
# Standard instructions: addi r3,r3,4; blr.
Path(sys.argv[1]).write_bytes(struct.pack('>II',(14<<26)|(3<<21)|(3<<16)|4,0x4e800020))
PY
python3 -B translate.py "$tmp/input.ppc" > "$tmp/guest.c"
cat > "$tmp/check.c" <<'EOF'
#include <stdint.h>
#include <stdio.h>
extern int guest(uint32_t *, const unsigned char *, uint32_t);
static int check(uint32_t x) {
  uint32_t r[32];
  for (unsigned i=0;i<32;++i) r[i]=UINT32_C(0xabab0000)+i;
  r[3] = x;
  if (guest(r,0,0)) return 0;
  if (r[3] != ((uint64_t)x+4)%UINT64_C(4294967296)) return 0;
  for (unsigned i=0;i<32;++i) if(i!=3 && r[i]!=UINT32_C(0xabab0000)+i) return 0;
  return 1;
}
int main(void) {
  uint32_t boundaries[]={0,1,UINT32_MAX-4,UINT32_MAX-3,UINT32_MAX-1,UINT32_MAX,0x7fffffffu,0x80000000u};
  for(unsigned i=0;i<8;i++) if(!check(boundaries[i])) return 1;
  uint64_t x=1;
  for(unsigned i=0;i<4096;i++){
    x=(x*1664525u+1013904223u)%UINT64_C(4294967296);
    if(!check((uint32_t)x)) return 2;
  }
  puts("PASS: 4104 inputs; wrapping and unaffected registers checked");
}
EOF
cc -std=c11 -O2 -Wall -Wextra -Werror "$tmp/guest.c" "$tmp/check.c" -o "$tmp/check"
file "$tmp/check"
"$tmp/check"
