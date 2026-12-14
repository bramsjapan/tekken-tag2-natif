"""Synthetic distinction between carrying a pointer and accessing its target."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ppc_link import emit_sparse_functions


# Invented register allocation and offsets. No imported memory is provided.
def d(op, reg, base, disp):
    return (op << 26) | (reg << 21) | (base << 16) | (disp & 0xffff)


PREFIX = [
    d(36, 4, 3, 0),   # store the opaque address in a local slot
    d(36, 5, 3, 4),   # independent local write
    d(32, 6, 3, 0),   # recover the address from the local slot
]

HARNESS = r"""
#include <string.h>
static int request(unsigned i, u32 a, u32 width, u32 access, int granted) {
    const ProbeRequest *r = &probe_trace.requests[i];
    return r->address == a && r->width == width &&
           r->access == access && r->granted == granted;
}

static int check(u32 opaque, u32 base, u32 width, u32 access) {
    u8 local[12];
    memset(local, 0xcd, sizeof local);
    PpcRegion region = {local, 0x2000, sizeof local, PPC_READ | PPC_WRITE};
    State s = {.regions=&region, .region_count=1, .lr=0xdead};
    s.r[3]=0x2000; s.r[4]=opaque; s.r[5]=0x12345678; s.r[7]=0xaabbccdd;
    const u8 expected[] = {(u8)(opaque>>24), (u8)(opaque>>16),
                           (u8)(opaque>>8), (u8)opaque, 0x12, 0x34, 0x56, 0x78,
                           0xcd, 0xcd, 0xcd, 0xcd};
    probe_trace_reset();
    int status = guest_calls(&s);
    if (status != (width ? -1 : 1) || probe_trace.overflow ||
        probe_trace.count != (width ? 4u : 3u)) return 1;
    if (!request(0, 0x2000, 4, PPC_WRITE, 1) ||
        !request(1, 0x2004, 4, PPC_WRITE, 1) ||
        !request(2, 0x2000, 4, PPC_READ, 1)) return 2;
    if (width && !request(3, base, width, access, 0)) return 3;
    if (memcmp(local, expected, sizeof local) || s.r[6]!=opaque ||
        s.r[7]!=0xaabbccdd || s.lr!=0xdead) return 4;
    return 0;
}
"""


class OpaquePointer(unittest.TestCase):
    def run_case(self, tail, width=0, access="0", addresses=(0, 0)):
        words = PREFIX + tail
        block = struct.pack(f">{len(words)}I", *words)
        code = emit_sparse_functions({0x1000: block}, 0x1000, checkpoint=True)
        main = f"""
int main(void) {{
    int rc = check(0x5000, {addresses[0]}, {width}, {access});
    if (rc) return rc;
    return check(0x9000, {addresses[1]}, {width}, {access});
}}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "trace.c"
            exe = Path(tmp) / "trace"
            src.write_text('#include "tests/probe_memory_trace.h"\n' + code +
                           '\n#undef ppc_word\n#undef ppc_byte\n' + HARNESS + main,
                           encoding="utf-8")
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-I", str(ROOT),
                            str(src), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=5)

    def test_local_store_and_reload_only(self):
        self.run_case([])

    def test_word_read_tracks_pointer(self):
        self.run_case([d(32, 7, 6, 8)], 4, "PPC_READ", (0x5008, 0x9008))

    def test_byte_read_tracks_pointer(self):
        self.run_case([d(34, 7, 6, 3)], 1, "PPC_READ", (0x5003, 0x9003))

    def test_word_write_stops_before_following_local_write(self):
        self.run_case([d(36, 7, 6, 0), d(36, 7, 3, 8)], 4, "PPC_WRITE",
                      (0x5000, 0x9000))

    def test_unrelated_fault_does_not_follow_pointer(self):
        self.run_case([d(32, 7, 3, 12)], 4, "PPC_READ", (0x200c, 0x200c))


if __name__ == "__main__":
    unittest.main()
