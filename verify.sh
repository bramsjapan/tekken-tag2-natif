#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p build
python3 - <<'PY'
import struct
from pathlib import Path
w = [
  (32 << 26) | (4 << 21) | (3 << 16),               # lwz r4,0(r3)
  (14 << 26) | (5 << 21) | 0xfffe,                  # addi r5,0,-2
  (31 << 26) | (3 << 21) | (4 << 16) | (5<<11) | (266<<1), # add r3,r4,r5
  0x4e800020,                                     # blr
]
Path('build/fixture.ppc').write_bytes(struct.pack('>4I', *w))
Path('build/bad.ppc').write_bytes(struct.pack('>2I', 0xffffffff,0x4e800020))
PY
python3 -B translate.py build/fixture.ppc > build/guest.c
if python3 -B translate.py build/bad.ppc >build/bad.c 2>build/bad.log; then
  echo 'Unexpectedly emitted unsupported instruction' >&2; exit 1
fi
grep -q 'Unsupported instruction' build/bad.log
cc -std=c11 -O2 -Wall -Wextra -Werror build/guest.c harness.c -o build/prototype-linux
./build/prototype-linux
printf '%s\n' 'PASS: translated PPC32 function on x86-64 Linux, known arithmetic/big-endian result and four memory rejections; unsupported instruction rejected.'

if [ "${1-}" = '--windows' ]; then
  flags='-std=c11 -mabi=ms -D_WIN32 -O2 -ffreestanding -fno-stack-protector -fno-asynchronous-unwind-tables -fno-ident'
  cc $flags -c build/guest.c -o build/guest.o
  cc $flags -c harness.c -o build/harness.o
  ld -mi386pep --subsystem console -e mainCRTStartup -o build/prototype-windows.exe build/harness.o build/guest.o
  file build/prototype-windows.exe | grep 'PE32+.*x86-64'
fi
