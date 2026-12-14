"""List static RPX import relocations whose guest address is in [start, end)."""
import argparse
import json
from pathlib import Path
import struct
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ppc_link import ADDR32, ADDR16_LO, ADDR16_HA, REL24, U32
from rpx_image import MAX_RPX, PROGBITS, RELA, RPX, STRTAB, Symbol

TYPES = {ADDR32: "ADDR32", ADDR16_LO: "ADDR16_LO", ADDR16_HA: "ADDR16_HA",
         REL24: "REL24"}
EXECINSTR = 4


def import_name(image, table, symbol):
    if not 0 < table.link < len(image.sections) or image.sections[table.link].kind != STRTAB:
        raise ValueError("invalid symbol string table link")
    name = image.cstring(image.section_data(table.link), symbol.name_offset)
    prefix, _, module = image.names[symbol.section].partition("_")
    if prefix not in (".fimport", ".dimport") or not module or not name:
        raise ValueError("missing import name or unsupported import section")
    if "\ufffd" in module or "\ufffd" in name:
        raise ValueError("ambiguous import name")
    return module, name, prefix == ".fimport"


def category(image, target_id, address, kind, function, addend):
    if kind != REL24:
        return "function_reference" if function else "data_reference"
    section = image.sections[target_id]
    if not function or section.kind != PROGBITS or not section.flags & EXECINSTR or addend:
        return "unclassified"
    word, = struct.unpack_from(">I", image.section_data(target_id), address - section.address)
    # I-form opcode 18, AA clear. LK distinguishes bl from b.
    if word & 0xFC000002 != 0x48000000:
        return "unclassified"
    return "static_direct_call" if word & 1 else "branch_without_link"


def import_site(image, section, address, info, addend):
    """Describe one RELA entry after RPX.report has validated its indices."""
    rela = image.sections[section]
    table = image.sections[rela.link]
    symbols = image.section_data(rela.link)
    symbol = Symbol(*struct.unpack_from(">IIIBBH", symbols, (info >> 8) * 16))
    label = image.symbol_class(symbol)
    if label in ("unsupported", "out_of_range"):
        raise ValueError(f"inconsistent symbol at {address:#x}")
    if label != "import":
        return None
    module, name, function = import_name(image, table, symbol)
    kind = info & 255
    return {"address": f"0x{address:08x}", "module": module, "symbol": name,
            "type": TYPES[kind], "addend": addend,
            "category": category(image, rela.info, address, kind, function, addend)}


def list_import_sites(image, start, end):
    """Return one row per selected import. HA/LO addresses are halfword sites."""
    if not 0 <= start < end <= U32 + 1:
        raise ValueError("expected 0 <= start < end <= 2**32")
    # Validate all RELA links, strides, indices, supported kinds and target bounds.
    # No relocation is applied. The parser caches expanded sections for this pass.
    image.report()
    rows = []
    claimed = set()
    for i, rela in enumerate(image.sections):
        if rela.kind != RELA:
            continue
        for address, info, addend in struct.iter_unpack(">IIi", image.section_data(i)):
            kind = info & 255
            width = 2 if kind in (ADDR16_LO, ADDR16_HA) else 4
            if address >= end or address + width <= start:
                continue
            # Include local relocations and partial overlaps at the lower bound.
            for half in range(address, address + width, 2):
                if half in claimed:
                    raise ValueError(f"overlapping relocations near {address:#x}")
                claimed.add(half)
            if address < start:
                continue
            row = import_site(image, i, address, info, addend)
            if row is not None:
                rows.append(row)
    return sorted(rows, key=lambda row: row["address"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rpx", type=Path)
    parser.add_argument("start", type=lambda s: int(s, 0), help="inclusive, decimal or 0x...")
    parser.add_argument("end", type=lambda s: int(s, 0), help="exclusive, decimal or 0x...")
    args = parser.parse_args()
    try:
        with args.rpx.open("rb") as stream:
            raw = stream.read(MAX_RPX + 1)
        if len(raw) > MAX_RPX:
            raise ValueError("RPX exceeds parser size limit")
        rows = list_import_sites(RPX(raw), args.start, args.end)
        print(json.dumps({"scope": "static_only", "sites": rows}, indent=2))
    except (OSError, ValueError) as err:
        parser.exit(2, f"import sites: {err}\n")


if __name__ == "__main__":
    main()
