"""B-10: distinguish simple access refusals from other checkpoint failures."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from check_import_sites import fixture
from check_rpx import build
from ppc_link import emit_sparse_functions
from tools import explain_probe_stop as explain


HARNESS = r"""
#include "ppc_state.h"
#include <assert.h>
#include <string.h>

typedef int (*Probe)(State *);
static unsigned count;
static u32 event_pc;
static const char *kind;
static int event_status;

void guest_checkpoint_diagnostic(u32 pc, const char *category, int status) {
    ++count;
    event_pc = pc;
    kind = category;
    event_status = status;
}

int guest_import(State *s, u32 id) {
    assert(id == 7 && s->lr == 0x8100090cu);
    return -1;
}

static void check(Probe off, Probe on, u32 rights, int result, u32 pc, const char *category) {
    u8 prefix[] = {0x12, 0x34, 0x56, 0x78}, data[4], saved[4];
    PpcRegion map[] = {{prefix, 0x2000, 4, PPC_READ}, {data, 0x3004, 4, rights}};
    State s, baseline;
    for (unsigned enabled=0; enabled<2; ++enabled) {
        memset(&s, 0, sizeof s);
        memset(data, 0xa5, sizeof data);
        s.regions = map;
        s.region_count = 2;
        s.r[3] = 0x89abcdefu;
        s.r[4] = 0x3000;
        s.r[5] = 4;
        s.r[6] = 0x2000;
        s.lr = 0x9000;
        count = 0;
        int status = (enabled ? on : off)(&s);
        assert(status == result);
        assert(count == (unsigned)(enabled && category != NULL));
        if (count) {
            assert(event_pc == pc && event_status == -1);
            assert(strcmp(kind, category) == 0);
        }
        assert(s.r[7] == 0x12345678 && s.r[8] == 1);
        assert(s.r[9] == (unsigned)(result == 1));
        if (result == -1) {
            assert(s.r[4] == 0x3000 && s.r[3] == 0x89abcdefu);
            assert(ppc_load_word(data) == 0xa5a5a5a5u);
        }
        if (!enabled) {
            memcpy(&baseline, &s, sizeof s);
            memcpy(saved, data, sizeof data);
        } else {
            assert(!memcmp(&s, &baseline, sizeof s));
            assert(!memcmp(data, saved, sizeof data));
        }
    }
}
"""


class MemoryRefusedPC(unittest.TestCase):
    def test_native_first_refusal_and_silent_success(self):
        # RS/RT=r3, RA=r4, displacement 4 or RB=r5. A successful load
        # and an increment precede the tested access, a marker follows it.
        names = ("lwz", "lwzu", "lbz", "lbzu", "stw", "stwu", "stb")
        cases = [(name, op << 26 | 3 << 21 | 4 << 16 | 4)
                 for name, op in zip(names, range(32, 39))]
        cases += [("stbx", 0x7c6429ae), ("lwzx", 0x7c64282e), ("hook", 0x48000001)]
        calls = []
        sources = []
        declarations = []
        for index, (name, word) in enumerate(cases):
            base = 0x81000000 + index * 0x100
            code = struct.pack(">4I", 0x80e60000, 0x39080001, word, 0x39290001)
            opts = dict(checkpoint=True, import_calls={base + 8: 7} if name == "hook" else {})
            plain = emit_sparse_functions({base: code}, base, **opts)
            self.assertEqual(plain, emit_sparse_functions(
                {base: code}, base, checkpoint_diagnostics=False, **opts))
            self.assertNotIn("guest_checkpoint_diagnostic", plain)
            traced = emit_sparse_functions({base: code}, base, checkpoint_diagnostics=True, **opts)
            for suffix, source in (("off", plain), ("on", traced)):
                entry = name + "_" + suffix
                declarations.append(f"extern int {entry}(State *);")
                sources.append((entry, source.replace("int guest_calls(", f"int {entry}(")))
            pair = f"{name}_off, {name}_on"
            if name == "hook":
                calls.append(f'check({pair}, 3, -1, 0x81000908u, "hook_failure");')
                continue
            denied = "PPC_READ" if name.startswith("st") else "PPC_WRITE"
            category = 'NULL' if name == "lwzx" else '"memory_refused"'
            calls.append(f"check({pair}, {denied}, -1, {base + 8:#x}u, {category});")
            calls.append(f"check({pair}, PPC_READ | PPC_WRITE, 1, 0, NULL);")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = []
            for entry, source in sources:
                path = root / (entry + ".c")
                path.write_text(source, encoding="utf-8")
                files.append(str(path))
            harness = root / "check.c"
            harness.write_text(HARNESS + "\n".join(declarations + ["int main(void) {"]
                                                  + calls + ["return 0;", "}"]), encoding="utf-8")
            exe = root / "check"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2", "-I", str(ROOT),
                            "-Wall", "-Wextra", "-Werror", str(harness), *files,
                            "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)

    def test_report_does_not_infer_a_target(self):
        event = dict(pc="0x1000", category="memory_refused", status=-1)
        # Even if the image at this PC describes an import, the event alone
        # cannot establish any effective address, symbol or cause.
        report = explain.explain_probe_stop(fixture(), event)
        self.assertEqual(set(report), {"pc", "category", "status", "reason", "scope"})
        self.assertEqual(report["pc"], "0x00001000")
        self.assertEqual(report["category"], "memory_refused")
        self.assertEqual(report["status"], -1)
        self.assertIn("mémoire", report["reason"])
        self.assertNotIn("First", report["reason"])
        hook = explain.explain_probe_stop(fixture(), dict(event, category="hook_failure"))
        self.assertEqual(hook["target"]["symbol"], "First")

    def test_report_rejects_bad_status_pc_or_image(self):
        event = dict(pc=0x1000, category="memory_refused", status=-1)
        for status in (0, 1, -8, -2, True, -1.0):
            with self.subTest(status=status), self.assertRaises(ValueError):
                explain.explain_probe_stop(build(), dict(event, status=status))
        for pc in (0x1002, 0x2000):
            with self.subTest(pc=pc), self.assertRaises(ValueError):
                explain.explain_probe_stop(build(), dict(event, pc=pc))
        with self.assertRaises(ValueError):
            explain.explain_probe_stop(build(symbol_overflow=True), event)


if __name__ == "__main__":
    unittest.main()
