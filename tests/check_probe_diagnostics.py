"""Synthetic PPC only. Compare the default and instrumented C in one process."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ppc_link import BCTRL, BLR, emit_sparse_functions

BASE = 0x81234000
BL = 0x48000001


def emit(words, **options):
    data = struct.pack(f">{len(words)}I", *words)
    return emit_sparse_functions({BASE: data}, BASE, checkpoint=True, **options)


# Literal pre-A-08 output for all three instrumented return sites.
LEGACY = """\
#include "ppc_state.h"
extern int guest_import(State *s, u32 id);
static int f_81234000(State *s, u32 depth);
static int f_81234000(State *s, u32 depth) {
  (void)depth;
  s->lr = 0x81234004u;
  int status0 = guest_import(s, 7u);
  if (status0) return status0;
  return 1; /* explicit checkpoint before the instruction */
  return -8; /* explicitly unimplemented checkpoint path */
  return 1; /* checkpoint, not guest return */
}
int guest_calls(State *s) { return s && ppc_valid_map(s) ? f_81234000(s, 0) : -1; }
"""


HARNESS = r"""
#include "ppc_state.h"
#include <assert.h>
#include <string.h>

typedef int (*Probe)(State *);
extern int stop_off(State *), stop_on(State *), skip_off(State *), skip_on(State *);
extern int direct_off(State *), direct_on(State *), indirect_off(State *), indirect_on(State *);

static unsigned events, calls;
static u32 event_pc;
static const char *event_kind;
static int event_status, hook_status;

void guest_checkpoint_diagnostic(u32 pc, const char *category, int status) {
    ++events;
    event_pc = pc;
    event_kind = category;
    event_status = status;
}

int guest_import(State *s, u32 id) {
    assert(id == 7u && s->lr == 0x81234010u);
    ++calls;
    s->r[9] += 5u;
    if (hook_status) s->lr = 0xdeadbeefu; /* neither the site nor its return PC */
    return hook_status;
}

static void compare(Probe off, Probe on, int hook_result, u32 ctr, u32 permissions,
                    int expected, unsigned expected_calls, u32 pc, const char *kind) {
    u8 memory[12], saved[12] = {0};
    PpcRegion region = {memory, 0x4000u, sizeof memory, permissions};
    State s, baseline = {0};
    hook_status = hook_result;
    for (unsigned enabled = 0; enabled <= 1; ++enabled) {
        memset(&s, 0, sizeof s);
        memset(memory, 0xa5, sizeof memory);
        s.regions = &region;
        s.region_count = 1;
        s.lr = 0x12345678u;
        s.ctr = ctr;
        s.xer = 0x80000000u;
        s.cr = 0x55555555u;
        s.loop_budget = 19;
        s.fpr[5] = 0x1111222233334444ull;
        s.r[3] = 41;
        s.r[4] = region.base;
        calls = events = 0;
        int status = (enabled ? on : off)(&s);
        assert(status == expected && calls == expected_calls);
        assert(events == (unsigned)(enabled && kind != NULL));
        if (events) {
            assert(event_pc == pc && event_status == status);
            assert(strcmp(event_kind, kind) == 0);
        }
        assert(s.r[3] == 42 && s.r[9] == 5u * expected_calls);
        assert(region.permissions == permissions && region.bytes == memory);
        assert(region.base == 0x4000u && region.size == sizeof memory);
        if (permissions & PPC_WRITE) assert(ppc_load_word(memory + 4) == 42);
        else assert(ppc_load_word(memory + 4) == 0xa5a5a5a5u);
        if (!enabled) {
            memcpy(&baseline, &s, sizeof s);
            memcpy(saved, memory, sizeof saved);
        } else {
            assert(memcmp(&baseline, &s, sizeof s) == 0);
            assert(memcmp(saved, memory, sizeof saved) == 0);
        }
    }
}

int main(void) {
    const u32 rw = PPC_READ | PPC_WRITE;
    compare(stop_off, stop_on, 0, 0, rw, 1, 0, 0x81234008u, "explicit_stop");
    compare(skip_off, skip_on, 0, 0, rw, -8, 0, 0x8123400cu, "uncovered_path");
    compare(direct_off, direct_on, -8, 0, rw, -8, 1, 0x8123400cu, "hook_failure");
    compare(indirect_off, indirect_on, 1, 0x2000, rw, 1, 1, 0x8123400cu, "hook_failure");
    compare(direct_off, direct_on, 0, 0, rw, 0, 1, 0, NULL);
    compare(indirect_off, indirect_on, 0, 0x2000, rw, 0, 1, 0, NULL);
    /* Neither the denied target nor the read-only region reaches the hook. */
    compare(indirect_off, indirect_on, 0, 0x3000, rw, -3, 0, 0, NULL);
    compare(direct_off, direct_on, 0, 0, PPC_READ, -1, 0, 0x81234004u, "memory_refused");
    return 0;
}
"""


class ProbeDiagnosticsTests(unittest.TestCase):
    def test_exact_default_output(self):
        options = dict(import_calls={BASE: 7}, checkpoint_stops=[BASE + 4],
                       checkpoint_skips=[BASE + 8])
        words = (BL, 0xffffffff, 0xffffffff)
        self.assertEqual(emit(words, **options), LEGACY)
        self.assertEqual(emit(words, checkpoint_diagnostics=False, **options), LEGACY)

    def test_opt_in_and_rejections(self):
        with self.assertRaises(ValueError):
            emit_sparse_functions({BASE: struct.pack(">I", BLR)}, BASE,
                                  checkpoint_diagnostics=True)
        for enabled in (False, True):
            with self.assertRaises(ValueError):
                emit((BL,), checkpoint_diagnostics=enabled)
            with self.assertRaises(ValueError):
                emit((BCTRL,), checkpoint_diagnostics=enabled, permit_dynamic=False,
                     checkpoint_indirect_calls={BASE: (0x2000, 7)})
            with self.assertRaises(ValueError):
                emit((BL,), checkpoint_diagnostics=enabled, import_calls={BASE: 0})

    def test_native_equivalence(self):
        # addi r3,r3,1; stw r3,4(r4); mflr r11; call; mtlr r11; blr
        prefix = (0x38630001, 0x90640004)
        call = prefix + (0x7d6802a6,)
        tail = (0x7d6803a6, BLR)
        cases = [
            ("stop", prefix + (0xffffffff,), dict(checkpoint_stops=[BASE + 8])),
            ("skip", call + (0xffffffff,), dict(checkpoint_skips=[BASE + 12])),
            ("direct", call + (BL,) + tail, dict(import_calls={BASE + 12: 7})),
            ("indirect", call + (BCTRL,) + tail,
             dict(checkpoint_indirect_calls={BASE + 12: (0x2000, 7)})),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            harness = root / "harness.c"
            harness.write_text(HARNESS, encoding="utf-8")
            files = [str(harness)]
            for name, words, options in cases:
                plain = emit(words, **options)
                self.assertEqual(plain, emit(words, checkpoint_diagnostics=False, **options))
                self.assertNotIn("guest_checkpoint_diagnostic", plain)
                traced = emit(words, checkpoint_diagnostics=True, **options)
                for suffix, source in (("off", plain), ("on", traced)):
                    entry = name + "_" + suffix
                    path = root / (entry + ".c")
                    path.write_text(source.replace("int guest_calls(", "int " + entry + "("),
                                    encoding="utf-8")
                    files.append(str(path))
            exe = root / "check"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2", "-Wall",
                            "-Wextra", "-Werror", "-I", str(ROOT), *files, "-o", str(exe)],
                           check=True)
            subprocess.run([str(exe)], check=True, timeout=15)


if __name__ == "__main__":
    unittest.main()
