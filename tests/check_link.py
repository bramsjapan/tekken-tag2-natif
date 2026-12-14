import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ppc_link import (ADDR32, ADDR16_LO, ADDR16_HA, REL24, BLR, Reloc, apply_relocations, emit_calls)

def words(*v):
    return struct.pack(f">{len(v)}I", *v)

class LinkTests(unittest.TestCase):
    def test_addresses(self):
        relocs = [Reloc(0,ADDR32,0xfffffff0,32), Reloc(4,ADDR16_LO,0x12347fff,1),
                  Reloc(6,ADDR16_HA,0x12347fff,1),Reloc(8,ADDR16_HA,0xffff8000)]
        original = bytes(12)
        self.assertEqual(apply_relocations(original,0x2000,relocs).hex(),
                         "000000108000123500000000")
        self.assertEqual(original, bytes(12))

    def test_branch_boundaries_and_flags(self):
        p = 0x04000000
        for delta, encoded in [(0x01fffffc,0x49fffffd),(-0x02000000,0x4a000001),(-4,0x4bfffffd)]:
            with self.subTest(delta=delta):
                self.assertEqual(apply_relocations(words(0x48000001),p,[Reloc(0,REL24,p+delta)]),
                                 words(encoded))
        self.assertEqual(apply_relocations(words(0x48000000),p,[Reloc(0,REL24,p+4)]),words(0x48000004))
        self.assertEqual(apply_relocations(words(0x48000001),0xfffffffc,[Reloc(0,REL24,0)]),words(0x48000005))

    def test_relocation_rejections(self):
        p=0x04000000
        for r in (Reloc(0,99,p),Reloc(1,ADDR32,p),Reloc(4,ADDR32,p),Reloc(0,REL24,p+2),
                  Reloc(0,REL24,p+0x2000000),Reloc(0,REL24,p-0x2000004),Reloc(0,ADDR32,-1)):
            with self.subTest(reloc=r), self.assertRaises(ValueError):
                apply_relocations(words(0x48000001),p,[r])
        with self.assertRaises(ValueError):
            apply_relocations(words(0x48000003),p,[Reloc(0,REL24,p+4)])
        with self.assertRaises(ValueError):
            apply_relocations(words(0),p,[Reloc(0,ADDR32,p),Reloc(2,ADDR16_HA,p)])

    def test_translation_rejections(self):
        for buf, ranges in [(words(0x48000005,BLR),{0x1000:8}),
                            (words(0x48000001,BLR),{0x1000:8}),
                            (words(0xffffffff,BLR),{0x1000:8}),
                            (words(BLR,BLR),{0x1000:8,0x1004:4})]:
            with self.subTest(buf=buf), self.assertRaises(ValueError):
                emit_calls(buf,0x1000,ranges,0x1000)

    def test_link_translate_and_run_native(self):
        base, callee = 0x1000, 0x1020
        # Caller saves LR in r11, calls leaf, adds 3, restores LR and returns.
        toy = words(0x7d6802a6,0x48000001,0x38630003,0x7d6803a6,BLR,0,0,0,0x38630007,BLR)
        linked = apply_relocations(toy,base,[Reloc(4,REL24,callee)])
        self.assertEqual(linked[4:8].hex(),"4800001d")
        src=emit_calls(linked,base,{base:20,callee:8},base)
        self.assertIn("f_00001020(s, depth)",src)
        root=Path(__file__).parent
        with tempfile.TemporaryDirectory() as d:
            guest=Path(d)/"guest.c"
            guest.write_text(src)
            exe=Path(d)/"linked-test"
            subprocess.run([os.environ.get("CC","cc"),"-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(guest),str(root/"check_link_harness.c"),"-o",str(exe)],check=True)
            subprocess.run([str(exe)],check=True)
            if os.environ.get("CHECK_WINDOWS") == "1":
                objs=[]
                for c in (guest,root/"check_link_harness.c"):
                    obj=Path(d)/(c.stem+".o")
                    subprocess.run([os.environ.get("CC","cc"),"-std=c11","-I",str(ROOT),"-O2","-mabi=ms","-D_WIN32",
                                    "-ffreestanding","-fno-stack-protector","-fno-asynchronous-unwind-tables",
                                    "-fno-ident","-c",str(c),"-o",str(obj)],check=True)
                    objs.append(str(obj))
                pe=Path(d)/"linked-test.exe"
                subprocess.run(["ld","-mi386pep","--subsystem","console","-e","mainCRTStartup",
                                "-o",str(pe),*objs],check=True)
                b=pe.read_bytes()
                peoff=int.from_bytes(b[60:64],"little")
                self.assertEqual(b[peoff:peoff+6],b"PE\0\0\x64\x86")
                self.assertEqual(b[peoff+24:peoff+26],b"\x0b\x02")
                print("PE32+ x86-64 checked; not run on Windows.",flush=True)

if __name__ == "__main__":
    unittest.main()
