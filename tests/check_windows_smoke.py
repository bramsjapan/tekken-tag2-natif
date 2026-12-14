"""Synthetic PE headers and mocked processes. These tests never launch a binary."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest
from unittest.mock import patch

import check_link
from tools import windows_smoke as smoke


def synthetic_headers():
    # One file-backed .text section. No executable payload.
    data = bytearray(1024)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 128)
    data[128:132] = b"PE\0\0"
    struct.pack_into("<HH12xHH", data, 132, 0x8664, 1, 240, 0x22)
    opt = 152
    struct.pack_into("<H", data, opt, 0x20b)
    struct.pack_into("<I", data, opt + 16, 0x1000)
    struct.pack_into("<II", data, opt + 32, 4096, 512)
    struct.pack_into("<II", data, opt + 56, 8192, 512)
    struct.pack_into("<H", data, opt + 68, 3)
    struct.pack_into("<I", data, opt + 108, 16)
    section = opt + 240
    struct.pack_into("<8sIIII", data, section, b".text", 16, 4096, 512, 512)
    struct.pack_into("<I", data, section + 36, 0x60000020)
    return bytes(data)


class WindowsSmokeTests(unittest.TestCase):
    def test_existing_link_fixture_matches(self):
        # The original fixture is inline. Capture its C at the compiler boundary.
        captured = []

        def capture(argv, **kwargs):
            if "-c" not in argv and "-o" in argv:
                guest = next(Path(a) for a in argv if Path(a).name == "guest.c")
                captured.append(guest.read_text(encoding="utf-8"))
            return subprocess.CompletedProcess(argv, 0)

        with patch.dict(os.environ, {"CHECK_WINDOWS": "0"}), \
                patch.object(check_link.subprocess, "run", side_effect=capture):
            check_link.LinkTests("test_link_translate_and_run_native").test_link_translate_and_run_native()
        self.assertEqual(captured, [smoke.guest_source()])
        self.assertEqual(smoke.HARNESS, Path(check_link.__file__).with_name("check_link_harness.c"))

    def test_reject_malformed_or_wrong_architecture(self):
        good = synthetic_headers()
        smoke.inspect_pe(good)
        for length in (0, 63, 128, 151, 391, 431, 1023):
            with self.subTest(length=length), self.assertRaises(ValueError):
                smoke.inspect_pe(good[:length])
        for offset, fmt, value in (
                (0, "H", 0), (60, "I", 0xffffffff), (128, "I", 0),
                (132, "H", 0x14c), (132, "H", 0xaa64), (134, "H", 0),
                (148, "H", 0), (150, "H", 0x2002), (150, "H", 0),
                (152, "H", 0x10b), (168, "I", 0x1010), (220, "H", 2),
                (260, "I", 17), (412, "I", 513), (428, "I", 0x40000040)):
            bad = bytearray(good)
            struct.pack_into("<" + fmt, bad, offset, value)
            with self.subTest(offset=offset, value=value), self.assertRaises(ValueError):
                smoke.inspect_pe(bad)

    def setUp(self):
        self.payload = synthetic_headers()
        self.exit_code = 0
        self.commands = []
        self.fail_at = None
        finder = patch.object(smoke.shutil, "which", side_effect=lambda name: name)
        self.addCleanup(finder.stop)
        finder.start()
        runner = patch.object(smoke.subprocess, "run", side_effect=self.fake_run)
        self.addCleanup(runner.stop)
        runner.start()

    def fake_run(self, argv, **kwargs):
        self.commands.append(argv)
        if argv[0] in ("gcc", "ld"):
            self.assertTrue(kwargs["check"])
            if len(self.commands) == self.fail_at:
                raise subprocess.CalledProcessError(1, argv)
            if argv[0] == "ld" and self.payload is not None:
                Path(argv[argv.index("-o") + 1]).write_bytes(self.payload)
            return subprocess.CompletedProcess(argv, 0)
        self.assertFalse(kwargs.get("shell", False))
        self.assertEqual(argv, [str(kwargs["cwd"] / "linked-test.exe")])
        self.assertEqual(Path(argv[0]).read_bytes(), self.payload)
        return subprocess.CompletedProcess(argv, self.exit_code)

    def test_build_only_even_on_windows(self):
        with patch.object(smoke, "windows_x64", return_value=True):
            result = smoke.smoke()
        self.assertTrue(result["pe_x64_compiled_and_inspected"])
        self.assertEqual(result["windows_x64_execution"], "not_run")
        self.assertEqual([cmd[0] for cmd in self.commands], ["gcc", "gcc", "ld"])
        self.assertIn(str(smoke.HARNESS), self.commands[1])

    def test_run_requires_native_host_and_explicit_boolean(self):
        with patch.object(smoke, "windows_x64", return_value=False), self.assertRaises(ValueError):
            smoke.smoke(run=True)
        with self.assertRaises(ValueError):
            smoke.smoke(run="some.exe")
        self.assertFalse(self.commands)

    def test_linux_guard(self):
        with patch.object(sys, "platform", "linux"):
            self.assertFalse(smoke.windows_x64())

    def test_only_newly_linked_image(self):
        with patch.object(smoke, "windows_x64", return_value=True):
            result = smoke.smoke(run=True)
        self.assertEqual(result["windows_x64_execution"], "passed")
        self.assertEqual(len(self.commands), 4)
        link = self.commands[2]
        self.assertEqual(self.commands[3], [link[link.index("-o") + 1]])
        self.assertFalse(Path(self.commands[3][0]).exists())

    def test_compiler_and_linker_failures(self):
        for stage in (1, 2, 3):
            self.commands.clear()
            self.fail_at = stage
            with patch.object(smoke, "windows_x64", return_value=True), \
                    self.assertRaises(subprocess.CalledProcessError):
                smoke.smoke(run=True)
            self.assertEqual(len(self.commands), stage)

    def test_missing_or_invalid_output_never_launched(self):
        for self.payload in (None, b"not a PE"):
            self.commands.clear()
            with patch.object(smoke, "windows_x64", return_value=True), self.assertRaises(ValueError):
                smoke.smoke(run=True)
            self.assertEqual(len(self.commands), 3)

    def test_nonzero_harness_exit(self):
        self.exit_code = 2
        with patch.object(smoke, "windows_x64", return_value=True), \
                self.assertRaisesRegex(RuntimeError, "exited 2"):
            smoke.smoke(run=True)
