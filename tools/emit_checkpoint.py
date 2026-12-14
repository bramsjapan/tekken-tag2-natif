"""Emit one bounded checkpoint from an RPX and a UTF-8 JSON recipe.

Example for tests/check_rpx.py's synthetic build():
{"name":"probe_init","start":"0x1000","end":"0x1004","stops":[],"skips":[],
 "allowed_slots":[7],"calls":[{"address":"0x1000","slot":7,"target":"0x101c"}]}

An imported target is {"module":"fixture","symbol":"First"} instead.
Optional "tail_stops":[{"address":"0x1004","module":"fixture","symbol":"Second"}]
verifies an imported relative b at a site already in "stops". It binds no hook.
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
from ppc_link import REL24, U32, Reloc, apply_relocations, emit_sparse_functions
from rpx_image import ALLOC, MAX_RPX, PROGBITS, RELA, RPX
from tools.list_import_sites import EXECINSTR, import_site, list_import_sites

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


def _import_identity(target):
    module, symbol = target["module"], target["symbol"]
    if not all(isinstance(v, str) and v for v in (module, symbol)):
        raise ValueError("expected an import module and symbol")
    return module, symbol


def validate(spec):
    """Keep the original five-item result for callers validating plans."""
    return _validate(spec)[:5]


def _validate(spec):
    required = {"start", "end", "name", "stops", "skips", "calls", "allowed_slots"}
    if not isinstance(spec, dict) or set(spec) - {"back_edges", "tail_stops"} != required:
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
    tails = {}
    annotations = spec.get("tail_stops", [])
    if not isinstance(annotations, list):
        raise ValueError("tail_stops must be an array")
    stop_sites = set(stops)
    for item in annotations:
        if not isinstance(item, dict) or set(item) != {"address", "module", "symbol"}:
            raise ValueError("each tail stop requires address, module and symbol")
        pc = address(item["address"])
        if pc not in stop_sites or pc in tails:
            raise ValueError(f"tail stop must name a unique declared stop at {pc:#x}")
        tails[pc] = _import_identity(item)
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
            if set(target) != {"module", "symbol"}:
                raise ValueError("expected an import module and symbol")
            target = _import_identity(target)
        else:
            target = address(target)
        calls[pc] = (slot, target)
    return start, end, stops, skips, calls, tails


def _text_range(image, start, end):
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

    return ti, base, limit


def emit_checkpoint(raw, spec):
    """Single-recipe reference path, independent of the batch selection."""
    validated = _validate(spec)
    start, end, _, _, calls, _ = validated
    image = RPX(raw)
    region = _text_range(image, start, end)
    ti = region[0]
    # A-03 calls report() internally. Run the selected pass last so its
    # selected_unresolved list cannot be cleared by a later inventory pass.
    imports = {int(row["address"], 16): row for row in list_import_sites(image, start, end)}
    _, patched = image.report(apply_local=True, ranges=[(start, end)])
    # A resolved data relocation must not manufacture a plausible bl target.
    if calls:
        for i, section in enumerate(image.sections):
            if section.kind != RELA or section.info != ti:
                continue
            for site, info, _ in struct.iter_unpack(">IIi", image.section_data(i)):
                if (site & ~3) in calls and (info & 255) != REL24:
                    raise ValueError(f"non-REL24 relocation in call at {site:#x}")

    original = image.section_data(ti)
    base = region[1]
    block = patched.get(".text", original)[start - base:end - base]
    return _emit(image, spec, validated, region, block, imports, image.selected_unresolved)


def emit_batch(raw, specs):
    """Yield one C source per recipe. Share bytes, never per-recipe permissions."""
    specs = list(specs)
    if len(specs) == 1:
        yield emit_checkpoint(raw, specs[0])
        return
    image = RPX(raw)
    checked = [_validate(spec) for spec in specs]
    ranges = [(item[0], item[1]) for item in checked]
    regions = [_text_range(image, start, end) for start, end in ranges]
    selections = image.relocation_batch(ranges)
    for spec, validated, region, records in zip(specs, checked, regions, selections):
        start, end, _, _, calls, _ = validated
        ti, base, _ = region
        relocs = []
        imports = {}
        unresolved = []
        for record in records:
            site = record.address
            if (site & ~3) in calls and (record.info & 255) != REL24:
                raise ValueError(f"non-REL24 relocation in call at {site:#x}")
            if record.label in ("local", "absolute"):
                relocs.append(Reloc(site - start, record.info & 255, record.value, record.addend))
                continue
            unresolved.append((site, record.label))
            row = import_site(image, record.section, site, record.info, record.addend)
            if row is not None:
                imports[site] = row
        # Rebase offsets, not guest addresses. Patch a fresh slice for this
        # recipe only, even when another block includes the same instruction.
        original = image.section_data(ti)[start - base:end - base]
        block = apply_relocations(original, start, relocs)
        yield _emit(image, spec, validated, region, block, imports, unresolved)


def _emit(image, spec, validated, region, block, imports, unresolved):
    start, end, stops, skips, calls, tails = validated
    ti, base, limit = region
    pending = set(tails)
    for pc, reason in unresolved:
        row = imports.get(pc)
        if pc in pending:
            # A-03 classifies only relative b to a function import this way.
            if (reason != "import" or not row or row["category"] != "branch_without_link"
                    or row["type"] != "REL24" or row["addend"] != 0):
                raise ValueError(f"expected relative b to an imported function at {pc:#x}")
            if (row["module"], row["symbol"]) != tails[pc]:
                raise ValueError(f"tail stop import mismatch at {pc:#x}")
            pending.remove(pc)
            continue
        if (reason != "import" or not row or row["category"] != "static_direct_call"
                or pc not in calls):
            raise ValueError(f"unjustified relocation at {pc:#x} ({reason})")
    if pending:
        raise ValueError(f"unused tail stop at {min(pending):#x}")

    original = image.section_data(ti)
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
