"""Emit one bounded checkpoint from an RPX and a UTF-8 JSON recipe.

Example for tests/check_rpx.py's synthetic build():
{"name":"probe_init","start":"0x1000","end":"0x1004","stops":[],"skips":[],
 "allowed_slots":[7],"calls":[{"address":"0x1000","slot":7,"target":"0x101c"}]}

An imported target is {"module":"fixture","symbol":"First"} instead.
Optional "back_edges":true enables the emitter's budgeted backward branches.
"""
import argparse
import json
import os
from pathlib import Path
import re
import struct
import sys
import tempfile

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ppc_link import REL24, U32, emit_sparse_functions
from rpx_image import ALLOC, MAX_RPX, PROGBITS, RELA, RPX
from tools.list_import_sites import EXECINSTR, list_import_sites

MAX_RECIPE = 4 * 1024 * 1024
RESERVED = set("""
auto break case char const continue default do double else enum extern float for goto
if inline int long register restrict return short signed sizeof static struct switch
typedef union unsigned void volatile while alignas alignof bool constexpr false nullptr
static_assert thread_local true typeof typeof_unqual main guest_import State u8 u16 u32
u64 s8 s16 s32 s64 NULL
""".split())


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def address(value):
    if not isinstance(value, str) or not re.fullmatch(r"0x[0-9a-fA-F]{1,8}", value):
        raise ValueError("expected a hexadecimal guest address")
    n = int(value, 16)
    if n & 3:
        raise ValueError(f"unaligned instruction address {value}")
    return n


def slot_id(value):
    if type(value) is not int or not 1 <= value <= 65535:
        raise ValueError("slot must be an integer in 1..65535")
    return value


def validate(spec):
    required = {"start", "end", "name", "stops", "skips", "calls", "allowed_slots"}
    if not isinstance(spec, dict) or set(spec) - {"back_edges"} != required:
        raise ValueError("missing or unknown recipe fields")
    name = spec["name"]
    if (not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,62}", name)
            or name in RESERVED or name.startswith(("ppc_", "f_"))):
        raise ValueError("unsafe or reserved C entry name")
    start, end = address(spec["start"]), address(spec["end"])
    if not 0 < end - start <= 65536:
        raise ValueError("expected a nonempty range of at most 65536 bytes")
    if type(spec.get("back_edges", False)) is not bool:
        raise ValueError("back_edges must be boolean")
    for field in ("stops", "skips", "calls", "allowed_slots"):
        if not isinstance(spec[field], list):
            raise ValueError(f"{field} must be an array")
    allowed = {slot_id(n) for n in spec["allowed_slots"]}
    occupied = set()

    def site(value):
        pc = address(value)
        if not start <= pc < end or pc in occupied:
            raise ValueError(f"duplicate, conflicting or out-of-range site {pc:#x}")
        occupied.add(pc)
        return pc

    stops = [site(v) for v in spec["stops"]]
    skips = [site(v) for v in spec["skips"]]
    calls = {}
    for call in spec["calls"]:
        if not isinstance(call, dict) or set(call) != {"address", "slot", "target"}:
            raise ValueError("each call requires address, slot and target")
        pc = site(call["address"])
        slot = slot_id(call["slot"])
        if slot not in allowed:
            raise ValueError(f"unauthorized slot {slot} at {pc:#x}")
        target = call["target"]
        if isinstance(target, dict):
            if set(target) != {"module", "symbol"} or not all(
                    isinstance(v, str) and v for v in target.values()):
                raise ValueError("expected an import module and symbol")
            target = (target["module"], target["symbol"])
        else:
            target = address(target)
        calls[pc] = (slot, target)
    return start, end, stops, skips, calls


def emit_checkpoint(raw, spec):
    start, end, stops, skips, calls = validate(spec)
    image = RPX(raw)
    ti = image.index(".text")
    text = image.sections[ti]
    flags = ALLOC | EXECINSTR
    base = text.address
    limit = base + image.expanded_size(ti)
    if (text.kind != PROGBITS or text.flags & flags != flags or limit > U32 + 1
            or not base <= start < end <= limit):
        raise ValueError("range must be inside executable .text")
    # RELA selection is by virtual address. Do not mix in another section's sites.
    for i, section in enumerate(image.sections):
        if i != ti and section.flags & ALLOC and section.address < end:
            size = image.expanded_size(i)
            if size and section.address + size > start:
                raise ValueError("ambiguous section mapping")

    # A-03 calls report() internally. Run the selected pass last so its
    # selected_unresolved list cannot be cleared by a later inventory pass.
    imports = {int(row["address"], 16): row for row in list_import_sites(image, start, end)}
    _, patched = image.report(apply_local=True, ranges=[(start, end)])
    for pc, reason in image.selected_unresolved:
        row = imports.get(pc)
        if (reason != "import" or not row or row["category"] != "static_direct_call"
                or pc not in calls):
            raise ValueError(f"unjustified relocation at {pc:#x} ({reason})")

    # A resolved data relocation must not manufacture a plausible bl target.
    if calls:
        for i, section in enumerate(image.sections):
            if section.kind != RELA or section.info != ti:
                continue
            for site, info, _ in struct.iter_unpack(">IIi", image.section_data(i)):
                if (site & ~3) in calls and (info & 255) != REL24:
                    raise ValueError(f"non-REL24 relocation in call at {site:#x}")

    original = image.section_data(ti)
    block = patched.get(".text", original)[start - base:end - base]
    hooks = {}
    for pc, (slot, target) in calls.items():
        word, = struct.unpack_from(">I", block, pc - start)
        before, = struct.unpack_from(">I", original, pc - base)
        if any((w & 0xFC000003) != 0x48000001 for w in (before, word)):
            raise ValueError(f"expected relative bl at {pc:#x}")
        if pc in imports:
            row = imports[pc]
            actual = (row["module"], row["symbol"])
        else:
            # Sign-extend LI:00 before addition, wrapping in the PPC32 address space.
            delta = ((word & 0x03FFFFFC) ^ 0x02000000) - 0x02000000
            actual = (pc + delta) & U32
            if not base <= actual <= limit - 4:
                raise ValueError(f"nonlocal target at {pc:#x}")
        if actual != target:
            raise ValueError(f"call target mismatch at {pc:#x}: got {actual!r}")
        hooks[pc] = slot

    # The emitter rejects unbound calls and unused annotations. Stops halt
    # before the instruction. A skip is a failing path, never a successful one.
    source = emit_sparse_functions({start: block}, start, permit_dynamic=False,
                                   checkpoint=True, import_calls=hooks,
                                   checkpoint_stops=stops, checkpoint_skips=skips,
                                   checkpoint_back_edges=spec.get("back_edges", False))
    signature = "int guest_calls(State *s)"
    if source.count(signature) != 1:
        raise ValueError("unexpected checkpoint entry signature")
    return source.replace(signature, "int " + spec["name"] + "(State *s)")


def read_limited(path, limit):
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"{path} exceeds size limit")
    return data


def generate(rpx, recipe, output):
    if output.exists() and (output.samefile(rpx) or output.samefile(recipe)):
        raise ValueError("destination aliases an input")
    spec = json.loads(read_limited(recipe, MAX_RECIPE).decode("utf-8"),
                      object_pairs_hook=unique_object)
    source = emit_checkpoint(read_limited(rpx, MAX_RPX), spec)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as stream:
            tmp = Path(stream.name)
            stream.write(source.encode("utf-8"))
        os.replace(tmp, output)
        tmp = None
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("rpx", type=Path)
    parser.add_argument("recipe", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        generate(args.rpx, args.recipe, args.output)
    except (OSError, ValueError, RecursionError) as err:
        parser.exit(2, f"checkpoint: {err}\n")


if __name__ == "__main__":
    main()
