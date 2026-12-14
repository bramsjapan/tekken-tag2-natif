"""Project a UTF-8 nWiiURecomp report for compile_group.py, without reading an RPX.

Keep target.{sha256,entry_point} and functions[].{start,end,callees}.
Memory scales with the set of starts, the largest retained row, object keys
and nesting, not the entire report. Only the output has a byte cap.
Group selection and missing-edge checks are left to compile_group.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compile_group import MAX_MANIFEST, address

CHUNK = 64 * 1024
SPACE = re.compile(r"[ \t\r\n]*")
SPECIAL = re.compile(r'["\\\x00-\x1f]')
DIGITS = re.compile("[0-9]+")


class Reader:
    """Small pull reader. Validate discarded values too, even across chunks."""
    def __init__(self, stream):
        self.stream = stream
        self.buf = ""
        self.pos = 0

    def peek(self):
        if self.pos == len(self.buf):
            self.buf = self.stream.read(CHUNK)
            self.pos = 0
        return self.buf[self.pos:self.pos + 1]

    def token(self):
        while self.peek() in (" ", "\t", "\r", "\n"):
            self.pos = SPACE.match(self.buf, self.pos).end()
        return self.peek()

    def expect(self, char):
        if self.peek() != char:
            raise ValueError(f"expected {char!r} in JSON")
        self.pos += 1

    def string(self, keep=True):
        self.expect('"')
        parts = []
        while self.peek():
            match = SPECIAL.search(self.buf, self.pos)
            end = match.start() if match else len(self.buf)
            if keep:
                parts.append(self.buf[self.pos:end])
            self.pos = end
            if not match:
                continue
            char = match[0]
            self.pos += 1
            if char == '"':
                if keep:
                    return json.loads('"' + "".join(parts) + '"')
                return
            if char != "\\":
                raise ValueError("unescaped control character")
            escape = self.peek()
            if not escape or escape not in '"\\/bfnrtu':
                raise ValueError("invalid JSON escape")
            self.pos += 1
            if keep:
                parts.append("\\" + escape)
            if escape == "u":
                for _ in range(4):
                    digit = self.peek()
                    if not digit or digit not in "0123456789abcdefABCDEF":
                        raise ValueError("invalid Unicode escape")
                    if keep:
                        parts.append(digit)
                    self.pos += 1
        raise ValueError("unterminated string")

    def items(self, opening):
        closing = "}" if opening == "{" else "]"
        self.expect(opening)
        if self.token() != closing:
            while True:
                key = None
                if opening == "{":
                    key = self.string()
                    self.token()
                    self.expect(":")
                    self.token()
                yield key  # caller consumes exactly one value
                if self.token() != ",":
                    break
                self.pos += 1
                self.token()
        self.expect(closing)

    def digits(self):
        if not ("0" <= self.peek() <= "9"):
            raise ValueError("expected JSON number")
        while self.peek():
            match = DIGITS.match(self.buf, self.pos)
            if not match:
                break
            self.pos = match.end()

    def skip(self):
        ch = self.peek()
        if ch in ("{", "["):
            for _ in self.items(ch):
                self.skip()
        elif ch == '"':
            self.string(keep=False)
        elif ch in ("n", "t", "f"):
            for char in {"n": "null", "t": "true", "f": "false"}[ch]:
                self.expect(char)
        else:
            if ch == "-":
                self.pos += 1
            if self.peek() == "0":
                self.pos += 1
            else:
                self.digits()
            if self.peek() == ".":
                self.pos += 1
                self.digits()
            if self.peek() in ("e", "E"):
                self.pos += 1
                if self.peek() in ("+", "-"):
                    self.pos += 1
                self.digits()


def fields(reader, required):
    missing = set(required)
    for key in reader.items("{"):
        if key not in required:
            reader.skip()
        elif key not in missing:
            raise ValueError(f"duplicate {key}")
        else:
            missing.remove(key)
            yield key
    if missing:
        raise ValueError("missing " + ", ".join(sorted(missing)))


def location(reader):
    value = reader.string()
    if address(value) & 3:
        raise ValueError("unaligned code address")
    return value


def record(reader, required):
    result = {}
    for key in fields(reader, required):
        if key == "callees":
            result[key] = [location(reader) for _ in reader.items("[")]
        elif key == "sha256":
            value = reader.string()
            if not re.fullmatch("[0-9a-f]{64}", value):
                raise ValueError("expected lowercase SHA-256 as used by compile_group")
            result[key] = value
        else:
            result[key] = location(reader)
    return result


def write_projection(reader, out):
    def emit(data):
        if out.tell() + len(data) > MAX_MANIFEST:
            raise ValueError("projection exceeds compile_group.MAX_MANIFEST")
        out.write(data)

    def emit_record(row):
        emit(json.dumps(row, separators=(",", ":")).encode("ascii"))

    starts = set()
    reader.token()
    emit(b"{")
    for index, key in enumerate(fields(reader, ("target", "functions"))):
        if index:
            emit(b",")
        if key == "target":
            emit(b'"target":')
            emit_record(record(reader, ("entry_point", "sha256")))
            continue
        emit(b'"functions":[')
        for _ in reader.items("["):
            row = record(reader, ("start", "end", "callees"))
            start = address(row["start"])
            if start >= address(row["end"]) or start in starts:
                raise ValueError("invalid or duplicate function range")
            if starts:
                emit(b",")
            starts.add(start)
            emit_record(row)
        emit(b"]")
    if not starts or reader.token():
        raise ValueError("empty function table or trailing input")
    emit(b"}")


def project(source, destination):
    source, destination = Path(source), Path(destination)
    if destination.exists() and source.samefile(destination):
        raise ValueError("source and destination must differ")
    tmp = None
    try:
        with source.open("r", encoding="utf-8", newline="") as stream:
            with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as out:
                tmp = Path(out.name)
                write_projection(Reader(stream), out)
        os.replace(tmp, destination)
        tmp = None
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        project(args.source, args.destination)
    except (OSError, ValueError, RecursionError) as err:
        parser.exit(2, f"projection: {err}\n")


if __name__ == "__main__":
    main()
