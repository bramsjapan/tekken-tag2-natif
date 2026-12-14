"""Pressure tests for the serial CafeHeapProbe model on synthetic memory."""
import ctypes
import os
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE, SIZE, SLOTS = 0x2000, 256, 32
U32 = ctypes.c_uint32

# Keep the C layout private. Python sees only the result and live ranges.
BRIDGE = r"""
#include "cafe_heap_probe.h"

static CafeHeapProbe heap;
static State state;
static u8 memory[256];
static PpcRegion region = {memory, 0x2000, sizeof memory, PPC_READ | PPC_WRITE};

void reset_heap(void) {
    heap = (CafeHeapProbe){.base=region.base, .size=region.size};
    state = (State){.regions=&region, .region_count=1};
}

int allocate(u32 size, u32 alignment, u32 *result) {
    state.r[3] = size;
    state.r[4] = alignment;
    int status = cafe_heap_alloc(&heap, &state);
    *result = state.r[3];
    return status;
}

int release(u32 address) {
    state.r[3] = address;
    return cafe_heap_free(&heap, &state);
}

void ranges(u32 *pairs) {
    _Static_assert(CAFE_HEAP_SLOTS == 32, "review the slot saturation test");
    for (unsigned i = 0; i < CAFE_HEAP_SLOTS; ++i) {
        pairs[2*i] = heap.blocks[i].start;
        pairs[2*i+1] = heap.blocks[i].size;
    }
}
"""


class HeapStress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        source = Path(tmp.name) / "bridge.c"
        library = source.with_suffix(".so")
        source.write_text(BRIDGE, encoding="utf-8")
        subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2",
                        "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
                        "-I", str(ROOT), str(source), "-o", str(library)], check=True)
        cls.probe = ctypes.CDLL(str(library))
        cls.probe.reset_heap.argtypes = []
        cls.probe.reset_heap.restype = None
        cls.probe.allocate.argtypes = [U32, U32, ctypes.POINTER(U32)]
        cls.probe.allocate.restype = ctypes.c_int
        cls.probe.release.argtypes = [U32]
        cls.probe.release.restype = ctypes.c_int
        cls.probe.ranges.argtypes = [ctypes.POINTER(U32)]
        cls.probe.ranges.restype = None

    def setUp(self):
        self.probe.reset_heap()
        self.live = {}
        self.used = bytearray(SIZE)

    def check_ranges(self):
        pairs = (U32 * (2 * SLOTS))()
        self.probe.ranges(pairs)
        actual = list(zip(pairs[::2], pairs[1::2]))
        expected = list(self.live.items()) + [(0, 0)] * (SLOTS - len(self.live))
        self.assertCountEqual(actual, expected)

    def alloc(self, size, alignment):
        # Enumerate every legal offset, independently of slot order or first fit.
        possible = len(self.live) < SLOTS and any(
            (BASE + i) % alignment == 0 and not any(self.used[i:i+size])
            for i in range(SIZE - size + 1)
        )
        result = U32()
        self.assertEqual(self.probe.allocate(size, alignment, ctypes.byref(result)), 0)
        address = result.value
        self.assertEqual(bool(address), possible, (size, alignment, self.live))
        if address:
            offset = address - BASE
            self.assertGreaterEqual(offset, 0)
            self.assertLessEqual(offset + size, SIZE)
            self.assertEqual(address % alignment, 0)
            self.assertFalse(any(self.used[offset:offset+size]), "live block overlap")
            self.used[offset:offset+size] = bytes([1]) * size
            self.live[address] = size
        self.check_ranges()
        return address

    def free(self, address):
        self.assertEqual(self.probe.release(address), 0)
        size = self.live.pop(address)
        offset = address - BASE
        self.used[offset:offset+size] = bytes(size)
        self.check_ranges()

    def test_fragmented_holes_and_alignment(self):
        blocks = sorted(self.alloc(32, 32) for _ in range(8))
        self.free(blocks[1])
        self.free(blocks[4])
        self.assertEqual(self.alloc(33, 1), 0)  # 64 free bytes, no contiguous fit
        self.assertEqual(self.alloc(32, 64), blocks[4])
        self.assertEqual(self.alloc(32, 64), 0)  # remaining hole is misaligned
        self.assertEqual(self.alloc(32, 32), blocks[1])

    def test_slot_exhaustion_and_recovery(self):
        blocks = [self.alloc(1, 1) for _ in range(SLOTS)]
        self.assertEqual(self.used.count(0), 224)
        self.assertEqual(self.alloc(1, 1), 0)
        self.free(blocks[13])
        self.assertNotEqual(self.alloc(1, 1), 0)
        self.assertEqual(self.alloc(1, 1), 0)

    def test_deterministic_churn(self):
        rng = random.Random(0xB01)
        for step in range(2048):
            with self.subTest(step=step):
                if self.live and rng.randrange(100) < 40:
                    self.free(rng.choice(sorted(self.live)))
                else:
                    self.alloc(rng.randint(1, 40), 1 << rng.randrange(7))
        for address in sorted(self.live):
            self.free(address)
        self.assertEqual(self.alloc(SIZE, 1), BASE)


if __name__ == "__main__":
    unittest.main()
