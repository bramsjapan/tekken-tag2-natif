"""Synthetic PPC32 byte loads with base update and a bounded zero scan."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ppc_link import BLR, emit_sparse_functions


def lbzu(rt, ra, displacement):
    return (35 << 26) | (rt << 21) | (ra << 16) | (displacement & 0xffff)


def translate(*words):
    code = struct.pack(f">{len(words)}I", *words)
    return emit_sparse_functions({0x1000: code}, 0x1000)


def native(code, harness):
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "probe.c"
        binary = Path(tmp) / "probe"
        source.write_text(code + harness, encoding="utf-8")
        subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2",
                        "-Wall", "-Wextra", "-Werror", "-I", str(ROOT),
                        str(source), "-o", str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=5)


class LoadByteUpdate(unittest.TestCase):
    def test_negative_unaligned_zero_extension(self):
        native(translate(lbzu(5, 4, -3), BLR), r"""
int main(void) {
    u8 bytes[] = {0x11, 0x80, 0x22};
    PpcRegion region = {bytes, 0x2000, sizeof bytes, PPC_READ};
    State s = {.regions=&region, .region_count=1, .cr=0x12345678, .xer=0x87654321};
    for (u32 value = 0; value < 256; ++value) {
        bytes[1] = (u8)value;
        s.r[4] = 0x2004;
        s.r[5] = 0xffffffffu;
        if (guest_calls(&s) || s.r[4] != 0x2001 || s.r[5] != value) return 1;
        if (s.cr != 0x12345678 || s.xer != 0x87654321) return 2;
    }
    return 0;
}
""")

    def test_failed_load_preserves_both_registers(self):
        native(translate(lbzu(5, 4, 1), BLR), r"""
int main(void) {
    u8 byte = 0xfe;
    PpcRegion region = {&byte, 0x2001, 1, PPC_WRITE};
    State s = {.regions=&region, .region_count=1};
    s.r[4] = 0x2000;
    s.r[5] = 0xabcdef01;
    if (guest_calls(&s) != -1 || s.r[4] != 0x2000 || s.r[5] != 0xabcdef01) return 1;
    region.permissions = PPC_READ;
    if (guest_calls(&s) || s.r[4] != 0x2001 || s.r[5] != 0xfe) return 2;
    if (guest_calls(&s) != -1 || s.r[4] != 0x2001 || s.r[5] != 0xfe) return 3;
    return 0;
}
""")

    def test_invalid_update_rejected_before_compilation(self):
        for ra in (0, 5):
            with self.subTest(ra=ra), self.assertRaisesRegex(ValueError, "invalid base register"):
                translate(lbzu(5, ra, 1), BLR)

    def test_bounded_zero_scan(self):
        # lbzu r5,1(r4); cmpwi r5,0; bne -8; blr
        native(translate(lbzu(5, 4, 1), 0x2c050000, 0x4082fff8, BLR), r"""
static int scan(u8 *data, u32 size, u32 budget, int status, u32 last, u32 value) {
    State s = {.mem=data, .mem_base=0x3001, .mem_size=size, .loop_budget=budget};
    s.r[4] = 0x3000;
    s.r[5] = 0xdeadbeef;
    return guest_calls(&s) == status && s.r[4] == last && s.r[5] == value &&
           s.loop_budget == 0;
}
int main(void) {
    u8 data[] = {0x41, 0xff, 0, 0x72};
    if (!scan(data, 4, 2, 0, 0x3003, 0)) return 1;
    if (!scan(data + 2, 2, 0, 0, 0x3001, 0)) return 2;
    /* The zero is outside the mapped range. The failed read must not advance. */
    if (!scan(data, 2, 2, -1, 0x3002, 0xff)) return 3;
    data[2] = 0x42;
    if (!scan(data, 4, 1, -2, 0x3002, 0xff)) return 4;
    return 0;
}
""")


if __name__ == "__main__":
    unittest.main()
