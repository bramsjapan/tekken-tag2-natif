"""Explain one A-08 JSON event using only the instruction at its guest PC.

Usage: python3 tools/explain_probe_stop.py image.rpx event.json
Example event: {"pc":"0x1000","category":"hook_failure","status":-7}
A static target neither proves execution nor identifies a failing callee.
"""
import argparse
import json
from pathlib import Path
import struct
import sys
import zlib

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ppc_link import REL24, U32, Reloc, apply_relocations
from rpx_image import MAX_RPX, RPX
from tools.emit_checkpoint import _text_range, address, read_limited, unique_object
from tools.list_import_sites import import_site

REASONS = {
    "explicit_stop": "arrêt volontaire avant instruction",
    "uncovered_path": "chemin explicitement non couvert",
    "hook_failure": "échec du hook : site d’appel, cause interne non établie",
    "memory_refused": "accès mémoire refusé à cette instruction, cause non établie",
}


def validate_event(event):
    if not isinstance(event, dict) or set(event) != {"pc", "category", "status"}:
        raise ValueError("expected exactly pc, category, status")
    pc, category, status = event["pc"], event["category"], event["status"]
    if isinstance(pc, str):
        pc = address(pc)
    if type(pc) is not int or not 0 <= pc <= U32 or pc & 3:
        raise ValueError("expected aligned uint32 pc")
    if not isinstance(category, str) or category not in REASONS:
        raise ValueError("unknown A-08 category")
    if type(status) is not int or not -(1 << 31) <= status < (1 << 31):
        raise ValueError("expected signed 32-bit status")
    if ((category == "explicit_stop" and status != 1)
            or (category == "uncovered_path" and status != -8)
            or (category == "memory_refused" and status != -1)
            or (category == "hook_failure" and status == 0)):
        raise ValueError("status inconsistent with A-08 category")
    return pc, category, status


def _inspect_site(image, pc):
    """Validate the image and PC independently of any target inference."""
    ti, base, limit = _text_range(image, pc, pc + 4)
    selection = image.relocation_batch([(pc, pc + 4)])
    try:
        records = next(selection)
    except ValueError:
        # The global scan succeeded, but the selected writes conflict.
        return None

    word = image.section_data(ti)[pc - base:pc - base + 4]
    return base, limit, word, records


def static_target(image, pc):
    """Return (target, uncertainty). Never interpret an unresolved placeholder."""
    site = _inspect_site(image, pc)
    if site is None:
        return None, "ambiguous_relocation"
    base, limit, word, records = site
    if int.from_bytes(word, "big") & 0xFC000003 != 0x48000001:
        return None, "no_direct_bl"
    if records:
        if len(records) != 1 or records[0].info & 255 != REL24:
            return None, "not_single_rel24"
        row = records[0]
        if row.label == "import":
            try:
                site = import_site(image, row.section, pc, row.info, row.addend)
            except ValueError:
                return None, "invalid_import"
            if not site or site["category"] != "static_direct_call":
                return None, "unconfirmed_import"
            return {"kind": "import", "module": site["module"],
                    "symbol": site["symbol"]}, None
        if row.label not in ("local", "absolute"):
            return None, "unresolved_relocation"
        try:
            word = apply_relocations(word, pc, [Reloc(0, REL24, row.value, row.addend)])
        except ValueError:
            return None, "invalid_rel24"

    # LI:00 is a signed 26-bit byte offset relative to the branch itself.
    bits = int.from_bytes(word, "big") & 0x03FFFFFC
    target = (pc + ((bits ^ 0x02000000) - 0x02000000)) & U32
    if not base <= target <= limit - 4:
        return None, "outside_text"
    try:
        _text_range(image, target, target + 4)
    except ValueError:
        return None, "ambiguous_mapping"
    return {"kind": "local", "address": f"0x{target:08x}",
            "evidence": "REL24" if records else "bl"}, None


def explain_probe_stop(raw, event):
    pc, category, status = validate_event(event)
    image = RPX(raw)
    result = {"pc": f"0x{pc:08x}", "category": category, "status": status,
              "reason": REASONS[category], "scope": "static_only"}
    if category == "memory_refused":
        _inspect_site(image, pc)
        return result
    target, uncertainty = static_target(image, pc)
    if target is None:
        result["uncertainty"] = uncertainty
    else:
        result["target"] = target
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rpx", type=Path)
    parser.add_argument("event", type=Path)
    args = parser.parse_args()
    try:
        event = json.loads(read_limited(args.event, 4096).decode("utf-8"),
                           object_pairs_hook=unique_object)
        result = explain_probe_stop(read_limited(args.rpx, MAX_RPX), event)
    except (OSError, ValueError, RecursionError, struct.error, zlib.error) as error:
        parser.exit(2, f"explain probe stop: {error}\n")
    sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
