"""A-06: two synthetic A-04 recipes, a local C harness, no game input."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from check_rpx import build
from tools import run_native_probe as probe


HARNESS = """\
#include "ppc_state.h"
extern int probe_caller(State *);
extern int probe_leaf(State *);

int guest_import(State *s, u32 id) {
    if (id != 7u || s->lr != 0x1028u) return -1;
    return probe_leaf(s);
}

int main(void) {
    State s = {0};
    s.r[3] = 32u;
    s.lr = 0x80004000u;
    if (probe_caller(&s) != 0) return 9;
    if (s.r[3] != 42u || s.lr != 0x80004000u) return 10;
    return 0;
}
"""


def write_json(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


class NativeProbeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "local files"
        self.root.mkdir()
        self.rpx = self.root / "sample.rpx"
        self.rpx.write_bytes(build(chain=True))
        self.harness = self.root / "harness.c"
        self.harness.write_text(HARNESS, encoding="utf-8")
        self.plan = self.root / "plan.json"
        self.blocks = [{"recipe": "caller.json", "output": "caller.c"},
                       {"recipe": "leaf.json", "output": "leaf.c"}]
        write_json(self.plan, {"harness": "harness.c", "blocks": self.blocks})
        self.caller = dict(name="probe_caller", start="0x1020", end="0x1034",
                           stops=[], skips=[], allowed_slots=[7],
                           calls=[dict(address="0x1024", target="0x1040", slot=7)])
        self.leaf = dict(name="probe_leaf", start="0x1040", end="0x1048",
                         stops=[], skips=[], allowed_slots=[], calls=[])
        write_json(self.root / "caller.json", self.caller)
        write_json(self.root / "leaf.json", self.leaf)

    def rejected_before_compile(self):
        with patch.object(probe.sys, "platform", "linux"), \
                patch.object(probe.subprocess, "run") as run:
            with self.assertRaisesRegex(probe.ProbeError, "generation"):
                probe.run_probe(self.rpx, self.plan)
            run.assert_not_called()

    def test_duplicate_function(self):
        write_json(self.root / "leaf.json", dict(self.leaf, name="probe_caller"))
        self.rejected_before_compile()

    def test_duplicate_or_escaping_output(self):
        for output in ("caller.c", "../outside.c", "harness.c", "-o.c", "file.o"):
            with self.subTest(output=output):
                self.blocks[1]["output"] = output
                write_json(self.plan, dict(harness="harness.c", blocks=self.blocks))
                self.rejected_before_compile()

    def test_invalid_last_recipe(self):
        # The first block is valid. A-04 must reject this unbound call.
        write_json(self.root / "leaf.json", dict(self.caller, name="other", calls=[]))
        self.rejected_before_compile()
        self.assertFalse((self.root / "caller.c").exists())

    def test_no_external_command_or_binary(self):
        for key in ("executable", "compiler", "flags"):
            write_json(self.plan, {"harness": "harness.c", "blocks": self.blocks,
                                   key: "external"})
            self.rejected_before_compile()

    def test_non_linux(self):
        with patch.object(probe.sys, "platform", "darwin"), \
                patch.object(probe.subprocess, "run") as run:
            with self.assertRaisesRegex(probe.ProbeError, "Linux"):
                probe.run_probe(self.rpx, self.plan)
            run.assert_not_called()

    def test_compiler_failure_no_launch(self):
        with patch.object(probe.sys, "platform", "linux"), \
                patch.object(probe.subprocess, "run") as run:
            run.side_effect = subprocess.CalledProcessError(17, ["cc"])
            with self.assertRaisesRegex(probe.ProbeError, "compilation.*17"):
                probe.run_probe(self.rpx, self.plan)
            self.assertEqual(run.call_count, 1)
            self.assertTrue(run.call_args.kwargs["check"])
            self.assertFalse(Path(run.call_args.kwargs["cwd"]).exists())

    def test_compiler_created_nothing(self):
        with patch.object(probe.sys, "platform", "linux"), \
                patch.object(probe.subprocess, "run") as run:
            with self.assertRaisesRegex(probe.ProbeError, "compilation"):
                probe.run_probe(self.rpx, self.plan)
            self.assertEqual(run.call_count, 1)

    @unittest.skipUnless(sys.platform == "linux", "Linux executable permissions")
    def test_only_the_fresh_output_is_invoked(self):
        commands = []

        def simulate(argv, *, cwd, check, timeout):
            self.assertTrue(check)
            commands.append(argv)
            if len(commands) == 1:
                self.assertEqual(argv[0], "cc")
                self.assertEqual(argv[-2], "-o")
                self.assertIn(str(self.harness.resolve()), argv)
                for name in ("caller", "leaf"):
                    path = cwd / (name + ".c")
                    self.assertIn(str(path), argv)
                    self.assertIn("int probe_" + name + "(", path.read_text(encoding="utf-8"))
                exe = Path(argv[-1])
                self.assertEqual(exe.parent, cwd)
                self.assertFalse(exe.exists())
                exe.write_bytes(b"\x7fELFmock")
                exe.chmod(0o700)
            else:
                self.assertEqual(argv, [commands[0][-1]])
                raise subprocess.CalledProcessError(23, argv)

        with patch.object(probe.subprocess, "run", side_effect=simulate), \
                self.assertRaisesRegex(probe.ProbeError, "execution.*23"):
            probe.run_probe(self.rpx, self.plan)
        self.assertEqual(len(commands), 2)
        self.assertFalse(Path(commands[0][-1]).parent.exists())

    @unittest.skipUnless(sys.platform == "linux", "Linux symlink semantics")
    def test_link_to_existing_file_never_runs(self):
        def link(argv, **kwargs):
            Path(argv[-1]).symlink_to(sys.executable)

        with patch.object(probe.subprocess, "run", side_effect=link) as run, \
                self.assertRaisesRegex(probe.ProbeError, "compilation"):
            probe.run_probe(self.rpx, self.plan)
        self.assertEqual(run.call_count, 1)

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("cc"), "requires Linux cc")
    def test_two_blocks_real_cli(self):
        argv = [sys.executable, "-B", probe.__file__, str(self.rpx), str(self.plan)]
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        result = subprocess.run(argv, cwd=self.root.parent, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("execution: ok", result.stderr)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("cc"), "requires Linux cc")
    def test_nonzero_harness(self):
        self.harness.write_text(HARNESS.replace("return 0;", "return 23;"), encoding="utf-8")
        with self.assertRaisesRegex(probe.ProbeError, "execution.*23"):
            probe.run_probe(self.rpx, self.plan)
