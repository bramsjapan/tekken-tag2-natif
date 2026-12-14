"""Build and inspect the synthetic check_link PE. Only --run requests execution."""
import argparse
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))
from ppc_link import BLR, REL24, Reloc, apply_relocations, emit_calls

AMD64 = 0x8664
HARNESS = ROOT / "tests" / "check_link_harness.c"


def guest_source():
    # check_link.LinkTests.test_link_translate_and_run_native keeps this fixture
    # local to the test. check_windows_smoke compares both generated sources.
    base, callee = 0x1000, 0x1020
    toy = struct.pack(">10I", 0x7d6802a6, 0x48000001, 0x38630003, 0x7d6803a6,
                      BLR, 0, 0, 0, 0x38630007, BLR)
    linked = apply_relocations(toy, base, [Reloc(4, REL24, callee)])
    return emit_calls(linked, base, {base: 20, callee: 8}, base)


def inspect_pe(data):
    """Check the expected console PE32+ layout, not arbitrary loader semantics."""
    if len(data) < 64 or data[:2] != b"MZ":
        raise ValueError("invalid DOS header")
    pe, = struct.unpack_from("<I", data, 60)
    if not 64 <= pe <= len(data) - 24 or data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("invalid PE offset or signature")
    machine, count, opt_size, flags = struct.unpack_from("<HH12xHH", data, pe + 4)
    if machine != AMD64 or not flags & 2 or flags & 0x2000:
        raise ValueError("expected an executable AMD64 image, not a DLL")
    opt = pe + 24
    table = opt + opt_size
    if not 1 <= count <= 96 or opt_size < 112 or table + 40 * count > len(data):
        raise ValueError("invalid optional header or section table")
    magic, = struct.unpack_from("<H", data, opt)
    entry, = struct.unpack_from("<I", data, opt + 16)
    image_size, headers = struct.unpack_from("<II", data, opt + 56)
    subsystem, = struct.unpack_from("<H", data, opt + 68)
    directories, = struct.unpack_from("<I", data, opt + 108)
    if magic != 0x20b or subsystem != 3 or 112 + directories * 8 > opt_size:
        raise ValueError("invalid PE32+ console header")
    if not table + 40 * count <= headers <= len(data) or not headers <= entry < image_size:
        raise ValueError("invalid header size or entry point")
    executable = False
    for i in range(count):
        pos = table + 40 * i
        size, rva, raw_size, raw = struct.unpack_from("<IIII", data, pos + 8)
        attrs, = struct.unpack_from("<I", data, pos + 36)
        if raw_size and (raw < headers or raw + raw_size > len(data)):
            raise ValueError("invalid section file bounds")
        if rva + size > image_size:
            raise ValueError("invalid section image bounds")
        if 0 <= entry - rva < min(size, raw_size) and attrs & 0x20000000:
            executable = True
    if not executable:
        raise ValueError("entry point outside file-backed executable code")


def windows_x64():
    # Reject WOW64 and x64 emulation on ARM64. Fail closed on older systems.
    if sys.platform != "win32" or struct.calcsize("P") != 8:
        return False
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    query = getattr(kernel, "IsWow64Process2", None)
    if query is None:
        return False
    query.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.WORD),
                      ctypes.POINTER(wintypes.WORD)]
    query.restype = wintypes.BOOL
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    process, native = wintypes.WORD(), wintypes.WORD()
    if not query(kernel.GetCurrentProcess(), ctypes.byref(process), ctypes.byref(native)):
        raise ctypes.WinError(ctypes.get_last_error())
    return process.value == 0 and native.value == AMD64


def build(root):
    cc = shutil.which("gcc") or shutil.which("cc")
    ld = shutil.which("ld")
    if not cc or not ld:
        raise OSError("requires GCC and GNU ld with i386pep support")
    guest = root / "guest.c"
    guest.write_text(guest_source(), encoding="utf-8")
    objects = []
    for source in (guest, HARNESS):
        obj = root / (source.stem + ".o")
        subprocess.run([cc, "-std=c11", "-I", str(ROOT), "-O2", "-mabi=ms",
                        "-D_WIN32", "-ffreestanding", "-fno-stack-protector",
                        "-fno-asynchronous-unwind-tables", "-fno-ident",
                        "-c", str(source), "-o", str(obj)], cwd=root, check=True,
                       stdout=sys.stderr, timeout=60)
        objects.append(str(obj))
    exe = root / "linked-test.exe"
    if exe.exists() or exe.is_symlink():
        raise ValueError("unexpected pre-existing linker output")
    subprocess.run([ld, "-mi386pep", "--subsystem", "console", "-e", "mainCRTStartup",
                    "-o", str(exe), *objects], cwd=root, check=True,
                   stdout=sys.stderr, timeout=60)
    if exe.is_symlink() or not exe.is_file() or exe.stat().st_nlink != 1:
        raise ValueError("missing or indirect linker output")
    return exe


def smoke(*, run=False):
    if type(run) is not bool or (run and not windows_x64()):
        raise ValueError("--run requires native Windows x64 and 64-bit Python")
    with tempfile.TemporaryDirectory(prefix="link-smoke-") as tmp:
        root = Path(tmp).resolve()
        exe = build(root)
        inspect_pe(exe.read_bytes())
        result = {"pe_x64_compiled_and_inspected": True, "windows_x64_execution": "not_run"}
        if run:
            completed = subprocess.run([str(exe)], cwd=root, timeout=30, stdout=sys.stderr)
            if completed.returncode:
                raise RuntimeError(f"PE inspected but Windows harness exited {completed.returncode}")
            result["windows_x64_execution"] = "passed"
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--run", action="store_true", help="run only this build on native Windows x64")
    args = parser.parse_args()
    try:
        print(json.dumps(smoke(run=args.run)))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as err:
        parser.exit(2, f"windows smoke: {err}\n")


if __name__ == "__main__":
    main()
