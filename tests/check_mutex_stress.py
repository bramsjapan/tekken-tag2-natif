"""Boundary and failure atomicity tests for the serial OSMutex probe."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

HARNESS = r"""
#include "cafe_mutex_probe.h"
#include <assert.h>
#include <stdint.h>
#include <string.h>

enum { THREAD = 0x4000, QUEUE = 0x37c, MUTEX = 0x400, RW = PPC_READ | PPC_WRITE };
static u8 memory[0x480];
static PpcRegion regions[2];
static State s;

/* Byte-level expectations independent of the model's word helpers. */
static void put(u8 *p, u32 x) {
    p[0] = (u8)(x >> 24);
    p[1] = (u8)(x >> 16);
    p[2] = (u8)(x >> 8);
    p[3] = (u8)x;
}

static void setup(unsigned offset, int owned, u32 depth) {
    const u32 address = THREAD + offset;
    memset(memory, 0xa5, sizeof memory);
    regions[0] = (PpcRegion){memory, THREAD, MUTEX, RW};
    regions[1] = (PpcRegion){memory + MUTEX, THREAD + MUTEX, sizeof memory - MUTEX, RW};
    s = (State){.regions = regions, .region_count = 2, .lr = 11, .cr = 22,
                .xer = 33, .ctr = 44, .loop_budget = 55};
    for (unsigned i = 0; i < 32; ++i) {
        s.r[i] = 0xabcd0000u + i;
        s.fpr[i] = 0x1234567800000000ull + i;
    }
    s.r[3] = address;
    assert(ppc_valid_map(&s));
    u8 *m = memory + offset;
    put(m, 0x6d557458u);
    put(m + 4, 0);
    put(m + 12, 0);
    put(m + 16, 0);
    put(m + 20, address);
    put(m + 28, owned ? THREAD : 0);
    put(m + 32, depth);
    put(m + 36, 0);
    put(m + 40, 0);
    put(memory + QUEUE, owned ? address : 0);
    put(memory + QUEUE + 4, owned ? address : 0);
}

/* Both guest objects and their surrounding bytes share one backing array.
   On successful recursion only the four depth bytes may change. */
static void check_step(int acquire, int status, u32 next_depth) {
    const State before = s;
    u8 expected[sizeof memory];
    memcpy(expected, memory, sizeof memory);
    if (status == 0)
        put(expected + MUTEX + 32, next_depth);

    int actual = cafe_mutex_pair_probe(&s, THREAD, acquire);
    assert(memcmp(memory, expected, sizeof memory) == 0);
    assert(memcmp(s.r, before.r, sizeof s.r) == 0);
    assert(memcmp(s.fpr, before.fpr, sizeof s.fpr) == 0);
    assert(s.lr == before.lr && s.cr == before.cr && s.xer == before.xer);
    assert(s.ctr == before.ctr && s.loop_budget == before.loop_budget);
    assert(s.mem == before.mem && s.mem_base == before.mem_base && s.mem_size == before.mem_size);
    assert(s.regions == before.regions && s.region_count == before.region_count);
    assert(actual == status);
}

static void reject(int acquire) {
    check_step(acquire, CAFE_MUTEX_INVALID, 0);
}

int main(int argc, char **argv) {
    assert(argc == 2);
    if (!strcmp(argv[1], "depth")) {
        setup(MUTEX, 1, INT32_MAX - 1);
        check_step(1, 0, INT32_MAX);
        reject(1);
        check_step(0, 0, INT32_MAX - 1);
    } else if (!strcmp(argv[1], "inconsistent")) {
        for (int owned = 0; owned <= 1; ++owned) {
            setup(MUTEX, owned, owned ? 0 : 1);
            reject(1);
            reject(0);
        }
    } else if (!strcmp(argv[1], "overlap")) {
        /* The queue aliases 8 or 4 bytes of the mutex's zeroed link fields.
           Both spans are writable and the guest map itself remains valid. */
        setup(QUEUE - 36, 0, 0);
        reject(1);
        setup(QUEUE - 40, 0, 0);
        reject(1);
        setup(QUEUE - 44, 0, 0);  /* touching the boundary is legal */
        assert(cafe_mutex_pair_probe(&s, THREAD, 1) == 0);
    } else if (!strcmp(argv[1], "readonly")) {
        for (int zone = 0; zone < 2; ++zone) {
            setup(MUTEX, 0, 0);
            regions[zone].permissions = PPC_READ;
            reject(1);
            setup(MUTEX, 1, 1);
            regions[zone].permissions = PPC_READ;
            reject(0);
        }
    } else {
        return 2;
    }
    return 0;
}
"""


class MutexStress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        source = Path(tmp.name) / "mutex.c"
        source.write_text(HARNESS, encoding="utf-8")
        cls.binary = source.with_suffix("")
        subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2",
                        "-Wall", "-Wextra", "-Werror", "-I", str(ROOT),
                        str(source), "-o", str(cls.binary)], check=True)

    def test_signed_limit_and_release(self):
        subprocess.run([self.binary, "depth"], check=True)

    def test_owner_depth_contradictions(self):
        subprocess.run([self.binary, "inconsistent"], check=True)

    def test_guest_overlap_and_adjacent_control(self):
        subprocess.run([self.binary, "overlap"], check=True)

    def test_either_region_read_only(self):
        subprocess.run([self.binary, "readonly"], check=True)


if __name__ == "__main__":
    unittest.main()
