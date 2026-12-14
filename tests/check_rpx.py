"""All samples constructed here; no Wii U binary in the tests."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ppc_link import emit_calls
from rpx_image import RPX, ALLOC, ZLIB, IMPORTS, FILEINFO

def build(*, extra_reloc=None, malformed_compressed=False, symbol_overflow=False, chain=False):
    sections=b"\0.shstrtab\0.text\0.data\0.fimport_fixture\0.strtab\0.symtab\0.rela.text\0.rela.data\0.bss\0.fileinfo\0"
    image=bytearray(52)
    sh=[bytes(40)]
    def sec(name,k,flags,addr,data,link=0,info=0,stride=0,align=4,virtual_size=None):
        idx=sections.index(name.encode()+b"\0")
        off=len(image)
        image.extend(data)
        sh.append(struct.pack(">10I",idx,k,flags,addr,off,len(data) if virtual_size is None else virtual_size,link,info,align,stride))
    def sym(value,size,section): return struct.pack(">IIIBBH",0,value,size,0,0,section)
    def rel(addr,symbol,t,add=0): return struct.pack(">IIi",addr,(symbol<<8)|t,add)
    sec(".shstrtab",3,0,0,sections)
    tx=struct.pack(">8I",0x48000001,0x48000001,0x3c600000,0x38630000,0x48000001,0,0,0x4e800020)
    if chain:
        tx+=struct.pack(">10I",0x7d6802a6,0x48000001,0x38630003,0x7d6803a6,0x4e800020,
                        0,0,0,0x38630007,0x4e800020)
    comp=struct.pack(">I",len(tx)+int(malformed_compressed))+zlib.compress(tx)
    sec(".text",1,ALLOC|4|ZLIB,0x1000,comp)
    sec(".data",1,ALLOC,0x2000,bytes(12))
    sec(".fimport_fixture",IMPORTS,ALLOC,0x3000,bytes(16))
    sec(".strtab",3,0,0,b"\0")
    syms=(sym(0,0,0)+sym(0x101c,4,2)+sym(0x3008,0,4)
          +sym(0x2000,4,3)+sym(0x12348000,0,0xfff1)+sym(0x4004,4,9))
    if chain:
        syms+=sym(0x1040,8,2)
    sec(".symtab",2,0,0,syms,5,0,16)
    tr=(rel(0x1000,1,10)+rel(0x1004,2,10)+rel(0x100a,4,6)
        +rel(0x100e,4,4)+rel(0x1010,0,10))
    if chain:
        tr+=rel(0x1024,6,10)
    if extra_reloc is not None:
        tr+=rel(*extra_reloc)
    sec(".rela.text",4,0,0,tr,6,2,12)
    sec(".rela.data",4,0,0,rel(0x2000,99 if symbol_overflow else 1,1)+rel(0x2004,5,1),6,3,12)
    sec(".bss",8,ALLOC,0x4000,b"",virtual_size=16)
    sec(".fileinfo",FILEINFO,0,0,struct.pack(">I",0xcafe0402)+bytes(60))
    offset=len(image)
    image.extend(b"".join(sh))
    image[:9]=b"\x7fELF\x01\x02\x01\xca\xfe"
    struct.pack_into(">HHI",image,16,0xfe01,20,1)
    struct.pack_into(">I",image,24,0x1020 if chain else 0x1000)
    struct.pack_into(">I",image,32,offset)
    struct.pack_into(">HHHHHH",image,40,52,0,0,40,len(sh),1)
    return bytes(image)

class RPXTests(unittest.TestCase):
    def test_inventory(self):
        image=RPX(build())
        meta,sections=image.report()
        self.assertEqual(meta["symbol_classes"],{"local":3,"absolute":2,"import":1,"undefined":1})
        self.assertEqual(meta["import_sites_by_section"],{".fimport_fixture":1})
        self.assertEqual(meta["types"],{10:3,6:1,4:1,1:2})
        self.assertEqual(meta["remaining_unapplied"],7)
        self.assertEqual(sections,{})

    def test_apply_only_resolved_entries_to_a_copy(self):
        raw=build()
        image=RPX(raw)
        a=image.section_data(image.index(".text"))
        meta,sections=image.report(apply_local=True)
        self.assertEqual((meta["processed_local"],meta["remaining_unapplied"]),(5,2))
        self.assertEqual(sections[".text"][:20].hex(),"4800001d480000013c6012353863800048000001")
        self.assertEqual(sections[".data"].hex(),"0000101c0000400400000000")
        self.assertEqual(a[:4],bytes.fromhex("48000001"))
        self.assertEqual(image.raw,raw)
        self.assertEqual(image.section_data(image.index(".bss")),bytes(16))

    def test_reject_invalid(self):
        for raw in (build(symbol_overflow=True),build(extra_reloc=(0x101e,1,10)),
                    build(extra_reloc=(0x1004,1,10)),build(extra_reloc=(0x1008,1,99)),
                    build(malformed_compressed=True)):
            with self.subTest(length=len(raw)),self.assertRaises(ValueError):
                RPX(raw).report(apply_local=True)

    def test_rpx_to_native(self):
        image=RPX(build(chain=True))
        meta, sections=image.report(apply_local=True)
        self.assertEqual((meta["processed_local"],meta["remaining_unapplied"]),(6,2))
        text=sections[".text"]
        self.assertEqual(text[0x24:0x28].hex(),"4800001d")
        src=emit_calls(text,0x1000,{0x1020:20,0x1040:8},entry=0x1020)
        with tempfile.TemporaryDirectory() as d:
            guest=Path(d)/"guest.c"
            guest.write_text(src)
            exe=Path(d)/"rpx-native"
            harness=Path(__file__).with_name("check_link_harness.c")
            subprocess.run([os.environ.get("CC","cc"),"-std=c11","-I",str(ROOT),"-O2","-Wall","-Wextra","-Werror",
                            str(guest),str(harness),"-o",str(exe)],check=True)
            subprocess.run([str(exe)],check=True)

    def test_header_and_fileinfo_required(self):
        for offset in (7,8,24):
            malformed=bytearray(build())
            malformed[offset]^=0xff
            with self.subTest(offset=offset),self.assertRaises(ValueError):
                RPX(bytes(malformed))
        malformed=bytearray(build())
        i=malformed.index(bytes.fromhex("cafe0402"))
        malformed[i]^=0xff
        with self.assertRaises(ValueError):
            RPX(bytes(malformed))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"synthetic.rpx"
            original=build()
            p.write_bytes(original)
            cmd=[sys.executable,"-B",str(Path(__file__).resolve().parents[1]/"rpx_image.py"),str(p),"--apply-local"]
            out=subprocess.run(cmd,capture_output=True,check=True,text=True)
            result=json.loads(out.stdout)
            self.assertEqual(result["processed_local"],5)
            self.assertFalse(result["original_modified"])
            self.assertEqual(p.read_bytes(),original)
            self.assertEqual(list(Path(d).iterdir()),[p])

if __name__=="__main__":
    unittest.main()
