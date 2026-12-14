"""Static preview of 1..8 explicit .text windows, at most 16 KiB combined.

python3 -B tools/preview_checkpoint_blocks.py image.rpx windows.json
windows.json: [{"start":"0x1000","end":"0x1014"}] (end excluded).
Sites are sorted by guest PC. Absence of a finding does not prove that a
block can run. No control flow is followed and no C is saved or compiled.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import struct
import sys
import zlib

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ppc_link import REL24, U32, Reloc, apply_relocations, emit_sparse_functions
from rpx_image import MAX_RPX, RPX
from tools.emit_checkpoint import _text_range, address, read_limited, unique_object
from tools.explain_probe_stop import static_target
from tools.list_import_sites import import_site


def windows(spec):
    if not isinstance(spec, list) or not 1 <= len(spec) <= 8:
        raise ValueError("expected 1..8 windows")
    spans = []
    for item in spec:
        if not isinstance(item, dict) or set(item) != {"start", "end"}:
            raise ValueError("each window requires start and end")
        start, end = address(item["start"]), address(item["end"])
        if start >= end:
            raise ValueError("empty or reversed window")
        spans.append((start, end))
    spans.sort()
    if any(b > c for (_, b), (c, _) in zip(spans, spans[1:])):
        raise ValueError("overlapping windows")
    if sum(b - a for a, b in spans) > 16384:
        raise ValueError("combined windows exceed 16 KiB")
    return spans


class _PreviewImage(RPX):
    """Reuse A-07's validated pages even if an overlapping write stops selection."""

    def report(self, *, _pages):
        result = super().report(_pages=_pages)
        self.pages = _pages
        return result

    def select(self, spans):
        self.spans = spans
        selections = super().relocation_batch(spans)
        try:
            groups = list(selections)
        except ValueError as exc:
            if not str(exc).startswith("overlapping relocations near "):
                raise
            # A-07 closes its iterator on a selection conflict. The global
            # scan succeeded. Recover per word, never choosing a winning write.
            groups = [[row for page in self.pages.values() for row in page
                       if any(a <= row.address < b for a, b in spans)]]
        self.records = defaultdict(list)
        for group in groups:
            for row in group:
                self.records[row.address & ~3].append(row)
        del self.pages

    def relocation_batch(self, ranges):
        # A-09 asks for the four bytes at exactly one already selected PC.
        (pc, end), = ranges
        if pc & 3 or end != pc + 4 or not any(a <= pc < b for a, b in self.spans):
            raise ValueError("unexpected A-09 selection")
        return iter([self.records.get(pc, ())])


def finding(category, reason, **details):
    return dict(category=category, reason=reason, **details)


def dependency(reason, **details):
    return finding("dependency", reason, **details)


def unknown(reason):
    return finding("indeterminate", reason)


def branch(image, pc, word, start, end, rows):
    # Only decode control flow here. A-09 owns relative bl resolution.
    if word & 0xfc000003 == 0x48000001:
        target, why = static_target(image, pc)
        if target:
            return dependency("direct_call", target=target)
        if why == "outside_text":
            return dependency("call_outside_text")
        return unknown(why)
    if rows:
        row, = rows
        if row.label not in ("local", "absolute"):
            return unknown("unresolved_relocation")
        try:
            data = apply_relocations(word.to_bytes(4, "big"), pc,
                                     [Reloc(0, REL24, row.value, row.addend)])
        except ValueError:
            return unknown("invalid_rel24")
        word = int.from_bytes(data, "big")
    if word & 2:
        return dependency("absolute_transfer")
    sign = 0x8000 if word >> 26 == 16 else 0x02000000
    displacement = ((word & (2 * sign - 4)) ^ sign) - sign
    dest = (pc + displacement) & U32
    if not word & 1 and start <= dest < end:
        return None
    reason = "conditional_call" if word & 1 else "branch_outside_window"
    try:
        _text_range(image, dest, dest + 4)
    except ValueError:
        return dependency(reason)
    return dependency(reason, target={"kind": "local", "address": f"0x{dest:08x}",
                                      "evidence": "REL24" if rows else "displacement"})


def classify(image, pc, data, start, end):
    rows = image.records.get(pc, ())
    if len(rows) > 1:
        return unknown("multiple_relocations")
    word = int.from_bytes(data, "big")
    if rows:
        row, = rows
        kind = row.info & 255
        if row.label == "import":
            try:
                site = import_site(image, row.section, row.address, row.info, row.addend)
            except ValueError:
                return unknown("invalid_import")
            if not site or site["category"] == "unclassified":
                return unknown("unconfirmed_import")
            identity = dict(module=site["module"], symbol=site["symbol"])
            if kind != REL24:
                return dependency(site["category"], reference=identity)
            if site["category"] == "branch_without_link":
                return dependency("branch_without_link", target=dict(kind="import", **identity))
            # Direct calls go through A-09 below.
        if kind != REL24:
            # A low halfword can patch an ordinary immediate. Never treat
            # an address word or modified branch as evidence of an opcode.
            if (row.label not in ("local", "absolute") or row.address != pc + 2
                    or word >> 26 in (16, 17, 18, 19)):
                return unknown("non_branch_relocation")
            try:
                data = apply_relocations(data, pc, [Reloc(2, kind, row.value, row.addend)])
            except ValueError:
                return unknown("invalid_relocation")
        elif word >> 26 != 18:
            return unknown("invalid_rel24")

    if word >> 26 in (16, 18):
        return branch(image, pc, word, start, end, rows)
    if word >> 26 == 17:
        return dependency("system_call") if word & 2 else unknown("unconfirmed_system_call")
    # XL-form bclr/bcctr, including conditional returns and link variants.
    if word & 0xfc0007fe in (0x4c000020, 0x4c000420):
        return dependency("indirect_call" if word & 1 else "indirect_branch")
    try:
        emit_sparse_functions({pc: data}, pc, checkpoint=True, permit_dynamic=False)
    except ValueError as exc:
        # Only the translator's explicit, PC-specific refusal is conclusive.
        if str(exc) == f"unsupported opcode at {pc:08x}":
            return finding("rejected", "unsupported_opcode", word=f"0x{word:08x}")
        return unknown("isolated_translation_inconclusive")
    return None


def preview(raw, spec):
    spans = windows(spec)
    image = _PreviewImage(raw)
    regions = [_text_range(image, start, end) for start, end in spans]
    image.select(spans)
    sites = []
    for (start, end), (ti, base, _) in zip(spans, regions):
        text = image.section_data(ti)
        for pc in range(start, end, 4):
            row = classify(image, pc, text[pc-base:pc-base+4], start, end)
            if row:
                sites.append(dict(pc=f"0x{pc:08x}", **row))
    return {"scope": "static_only", "sites": sites}


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("rpx", type=Path)
    parser.add_argument("windows", type=Path)
    args = parser.parse_args()
    try:
        spec = json.loads(read_limited(args.windows, 65536).decode("utf-8"),
                          object_pairs_hook=unique_object)
        report = preview(read_limited(args.rpx, MAX_RPX), spec)
    except (OSError, ValueError, RecursionError, struct.error, zlib.error) as error:
        parser.exit(2, f"preview: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
