"""Stop before an exact bctrl without permitting dynamic transfers."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ppc_link import BCTR, BCTRL, BLR, emit_sparse_functions

BASE = 0x1000
ADD = 0x38630001  # addi r3,r3,1


def emit(*words, stops=(), **options):
    block = struct.pack(f">{len(words)}I", *words)
    return emit_sparse_functions({BASE: block}, BASE, checkpoint=True,
                                 permit_dynamic=False, checkpoint_stops=stops, **options)


class BctrlStop(unittest.TestCase):
    def test_exact_stop(self):
        for prefix in ((), (ADD,)):
            pc = BASE + 4 * len(prefix)
            for diagnostics in (False, True):
                opts = dict(stops=(pc,), checkpoint_diagnostics=diagnostics)
                code = emit(*prefix, BCTRL, **opts)
                self.assertEqual(code, emit(*prefix, ADD, **opts))
                self.assertNotIn("guest_import", code)
                self.assertNotIn("dispatch_known", code)
                self.assertNotIn("s->lr", code)
                self.assertNotIn("s->ctr", code)

    def test_no_other_transfer_allowed(self):
        for words, options in [
                ((BCTRL,), {}),
                ((ADD, BCTRL), {}),
                ((ADD, BCTRL), dict(stops=(BASE,))),
                ((BCTRL, BCTRL), dict(stops=(BASE,))),
                ((BCTRL,), dict(checkpoint_skips=(BASE,))),
                ((BCTRL,), dict(checkpoint_indirect_calls={BASE: (0x2000, 7)})),
                ((BCTR,), {}),
                ((BCTR,), dict(stops=(BASE,))),
                ((BCTRL, BCTR), dict(stops=(BASE, BASE+4)))]:
            with self.subTest(words=words, options=options):
                with self.assertRaisesRegex(ValueError, "unresolved indirect closure"):
                    emit(*words, **options)
        with self.assertRaisesRegex(ValueError, "unused bounded indirect call binding"):
            emit(BCTRL, stops=(BASE,), checkpoint_indirect_calls={BASE: (0x2000, 7)})

    def test_existing_output(self):
        # Literal reference for a previously accepted checkpoint and a normal return.
        head = ('#include "ppc_state.h"\n'
                'static int f_00001000(State *s, u32 depth);\n'
                'static int f_00001000(State *s, u32 depth) {\n')
        tail = ('}\nint guest_calls(State *s) { return s && ppc_valid_map(s) ? '
                'f_00001000(s, 0) : -1; }\n')
        self.assertEqual(emit(ADD, stops=(BASE,)), head +
                         '  (void)depth;\n'
                         '  return 1; /* explicit checkpoint before the instruction */\n'
                         '  return 1; /* checkpoint, not guest return */\n' + tail)
        normal = emit_sparse_functions({BASE: struct.pack(">I", BLR)}, BASE,
                                       permit_dynamic=False)
        self.assertEqual(normal, head + '  u32 expected = s->lr;\n  (void)depth;\n'
                         '  return s->lr == expected ? 0 : -1;\n' + tail)

    def test_native_stops_before_transfer(self):
        code = emit(ADD, BCTRL, ADD, stops=(BASE+4,), checkpoint_diagnostics=True)
        harness = r"""
#include <string.h>
static unsigned notifications, hooks;
static u32 site;
static int valid;
void guest_checkpoint_diagnostic(u32 pc, const char *kind, int status) {
    ++notifications;
    site = pc;
    valid = status == 1 && strcmp(kind, "explicit_stop") == 0;
}
int guest_import(State *s, u32 slot) {
    (void)s;
    (void)slot;
    ++hooks;
    return -1;
}
int main(void) {
    State s = {.lr=0xaabbccdd, .ctr=0x1000};
    s.r[3] = 41;
    if (guest_calls(&s) != 1 || hooks || notifications != 1 || !valid) return 1;
    if (site != 0x1004 || s.r[3] != 42) return 2;
    if (s.lr != 0xaabbccdd || s.ctr != 0x1000) return 3;
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "stop.c"
            exe = Path(tmp) / "stop"
            src.write_text(code + harness, encoding="utf-8")
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-I", str(ROOT),
                            str(src), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=5)


if __name__ == "__main__":
    unittest.main()
