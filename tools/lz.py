"""Falcom BZip mode 2 codec for container entry payloads.

The format (verified against ``data_sc`` containers; see ``docs/tech/formats.md``
§3) is *not* LZSS. A compressed entry payload stores a 14-byte frame followed by
a stream of 16-bit bit-fields interleaved with raw bytes:

    u32 end          == 16 + stream_len      (offset of the 4-byte footer)
    u32 plain_size
    u32 mode         == 2
    u16 stream_len
    u8  stream[stream_len]                   (starts with the first flag word)
    u8  term[2]      == 00 00
    u8  tag          == 0x06
    u8  first_byte   == plain[0]
    u8  pad[2]       == 00 00

Total stored size = ``20 + stream_len``.

The stream is consumed with a 16-bit little-endian register. The first word is
special: its low byte is skipped and its high byte supplies 8 flags, LSB first.
Afterwards the register is reloaded from the current byte position whenever it is
exhausted; bits are consumed LSB-first, and raw token bytes (literal bytes,
offset bytes, the low byte of a 13-bit opcode) advance the position independently.

    python tools/lz.py decompress IN OUT [--size N]
    python tools/lz.py compress IN OUT
    python tools/lz.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import struct
import sys
from pathlib import Path

from common import EXTRACT_DIR, iter_container_payloads

MODE = 2
TAG = 0x06
HEADER_SIZE = 14
FOOTER_SIZE = 6  # term[2] + tag + first_byte + pad[2]
MIN_MATCH = 2
MAX_COUNT = 269
MAX_LONG_OFFSET = 8191
MAX_SHORT_OFFSET = 255
MAX_CHAIN = 256
MAX_POSITIONS = 4096


class LzError(ValueError):
    """Raised when a payload is not a valid Falcom BZip mode-2 stream."""


class _BitReader:
    """Mirror of the verified decoder's bit/byte cursor.

    ``bit()`` consumes one bit from a 16-bit little-endian register, loading a
    new word from the current byte position when the old one is exhausted.
    ``u8()`` consumes one raw byte from that same position without disturbing the
    register, which is why token bits and raw bytes can interleave.
    """

    __slots__ = ("data", "pos", "bits", "nextbit", "label")

    def __init__(self, data: bytes, label: str = "stream") -> None:
        self.data = data
        self.pos = 0
        self.bits = 0
        self.nextbit = 0
        self.label = label

    def start(self) -> None:
        """Load the first flag word, skipping its low byte (reference behaviour)."""
        self._load()
        self.nextbit = 0x100

    def _load(self) -> None:
        if self.pos + 2 > len(self.data):
            raise LzError(
                f"{self.label}: truncated bit word at offset {self.pos} "
                f"(stream has {len(self.data)} bytes)"
            )
        self.bits = self.data[self.pos] | (self.data[self.pos + 1] << 8)
        self.pos += 2

    def bit(self) -> int:
        if self.nextbit == 0:
            self._load()
            self.nextbit = 1
        value = 1 if self.bits & self.nextbit else 0
        self.nextbit <<= 1
        if self.nextbit > 0x8000:
            self.nextbit = 0
        return value

    def u8(self) -> int:
        if self.pos >= len(self.data):
            raise LzError(
                f"{self.label}: truncated raw byte at offset {self.pos} "
                f"(stream has {len(self.data)} bytes)"
            )
        value = self.data[self.pos]
        self.pos += 1
        return value

    def read_bits(self, count: int) -> int:
        value = 0
        for _ in range(count % 8):
            value = (value << 1) | self.bit()
        for _ in range(count // 8):
            value = (value << 8) | self.u8()
        return value

    def read_count(self) -> int:
        if self.bit():
            return 2
        if self.bit():
            return 3
        if self.bit():
            return 4
        if self.bit():
            return 5
        if self.bit():
            return 6 + self.read_bits(3)
        return 14 + self.read_bits(8)


class _BitWriter:
    """Inverse of :class:`_BitReader`.

    Words and raw bytes are appended in exactly the order the decoder consumes
    them. A partially filled word may be followed by raw bytes; later bits keep
    filling that same word, matching the decoder's register/position split.
    """

    __slots__ = ("data", "word_off", "nextbit")

    def __init__(self) -> None:
        self.data = bytearray()
        self.word_off: int | None = None
        self.nextbit = 0

    def start(self) -> None:
        """Open the first flag word with its low byte reserved (skipped)."""
        self._new_word(first=True)

    def _new_word(self, first: bool = False) -> None:
        self.word_off = len(self.data)
        self.data += b"\x00\x00"
        self.nextbit = 0x100 if first else 1

    def bit(self, value: int) -> None:
        if self.nextbit == 0:
            self._new_word()
        if value:
            self.data[self.word_off] |= self.nextbit & 0xFF
            self.data[self.word_off + 1] |= (self.nextbit >> 8) & 0xFF
        self.nextbit <<= 1
        if self.nextbit > 0x8000:
            self.nextbit = 0

    def u8(self, value: int) -> None:
        self.data.append(value & 0xFF)

    def write_bits(self, value: int, count: int) -> None:
        remainder = count % 8
        full = count // 8
        for shift in range(remainder - 1, -1, -1):
            self.bit((value >> (full * 8 + shift)) & 1)
        for shift in range(full - 1, -1, -1):
            self.u8((value >> (8 * shift)) & 0xFF)

    def write_count(self, count: int) -> None:
        if count == 2:
            self.bit(1)
        elif count == 3:
            self.bit(0)
            self.bit(1)
        elif count == 4:
            self.bit(0)
            self.bit(0)
            self.bit(1)
        elif count == 5:
            self.bit(0)
            self.bit(0)
            self.bit(0)
            self.bit(1)
        elif 6 <= count <= 13:
            for _ in range(4):
                self.bit(0)
            self.bit(1)
            self.write_bits(count - 6, 3)
        elif 14 <= count <= MAX_COUNT:
            for _ in range(5):
                self.bit(0)
            self.write_bits(count - 14, 8)
        else:
            raise LzError(f"count {count} out of range 2..{MAX_COUNT}")


def _copy(out: bytearray, offset: int, count: int, plain_size: int, label: str) -> None:
    if offset <= 0:
        raise LzError(f"{label}: back-reference offset must be > 0, got {offset}")
    if offset > len(out):
        raise LzError(
            f"{label}: back-reference offset {offset} exceeds output length {len(out)}"
        )
    if count <= 0:
        raise LzError(f"{label}: back-reference count must be > 0, got {count}")
    if len(out) + count > plain_size:
        raise LzError(
            f"{label}: output would exceed declared plain_size {plain_size} "
            f"({len(out)} + {count})"
        )
    start = len(out) - offset
    for index in range(count):
        out.append(out[start + index])


def parse_entry_header(payload: bytes) -> tuple[int, int, int]:
    """Validate the framing and return ``(plain_size, mode, stream_len)``."""
    if len(payload) < HEADER_SIZE + FOOTER_SIZE:
        raise LzError(
            f"payload too short for a BZip frame: {len(payload)} bytes "
            f"(minimum {HEADER_SIZE + FOOTER_SIZE})"
        )
    end, plain_size, mode, stream_len = struct.unpack_from("<IIIH", payload, 0)
    if mode != MODE:
        raise LzError(f"unsupported BZip mode {mode} (only mode 2 is implemented)")
    if end != 16 + stream_len:
        raise LzError(
            f"footer offset {end} does not match 16 + stream_len ({16 + stream_len})"
        )
    expected = HEADER_SIZE + stream_len + FOOTER_SIZE
    if len(payload) != expected:
        raise LzError(
            f"stored size {len(payload)} does not match 20 + stream_len ({expected})"
        )
    footer = HEADER_SIZE + stream_len
    if payload[footer : footer + 2] != b"\x00\x00":
        raise LzError(
            f"footer terminator at {footer} is {payload[footer:footer + 2]!r}, "
            "expected 00 00"
        )
    if payload[footer + 2] != TAG:
        raise LzError(
            f"footer tag at {footer + 2} is 0x{payload[footer + 2]:02x}, "
            f"expected 0x{TAG:02x}"
        )
    if payload[footer + 4 : footer + 6] != b"\x00\x00":
        raise LzError(
            f"footer padding at {footer + 4} is {payload[footer + 4:footer + 6]!r}, "
            "expected 00 00"
        )
    return plain_size, mode, stream_len


def decompress_entry(payload: bytes) -> bytes:
    """Decode one compressed container entry payload to plain bytes.

    Raises :class:`LzError` with the failing offset and expectation on bad
    framing, truncated streams, invalid back-references or a size mismatch.
    """
    plain_size, _mode, stream_len = parse_entry_header(payload)
    stream = payload[HEADER_SIZE : HEADER_SIZE + stream_len]
    footer = HEADER_SIZE + stream_len
    first_byte = payload[footer + 3]

    reader = _BitReader(stream, "stream")
    reader.start()
    out = bytearray()
    label = "stream"

    while True:
        if not reader.bit():
            out.append(reader.u8())
            if len(out) > plain_size:
                raise LzError(
                    f"{label}: literal overruns declared plain_size {plain_size}"
                )
        elif not reader.bit():
            offset = reader.u8()
            count = reader.read_count()
            _copy(out, offset, count, plain_size, label)
        else:
            opcode = reader.read_bits(13)
            if opcode == 0:
                break
            if opcode == 1:
                count = reader.read_bits(12) if reader.bit() else reader.read_bits(4)
                value = reader.u8()
                total = 14 + count
                if len(out) + total > plain_size:
                    raise LzError(
                        f"{label}: constant run of {total} overruns declared "
                        f"plain_size {plain_size} at output {len(out)}"
                    )
                out.extend([value] * total)
            else:
                _copy(out, opcode, reader.read_count(), plain_size, label)

    if len(out) != plain_size:
        raise LzError(
            f"{label}: decoded {len(out)} bytes but header declares {plain_size}"
        )
    if plain_size and first_byte != out[0]:
        raise LzError(
            f"footer first_byte 0x{first_byte:02x} does not match plain[0] "
            f"0x{out[0]:02x}"
        )
    return bytes(out)


def _longest_match(plain: bytes, index: dict[int, list[int]], pos: int) -> tuple[int, int]:
    """Return ``(offset, length)`` for the best match at ``pos`` (0, 0 if none)."""
    size = len(plain)
    if pos + 1 >= size:
        return 0, 0
    key = plain[pos] | (plain[pos + 1] << 8)
    positions = index.get(key)
    if not positions:
        return 0, 0

    limit = min(MAX_COUNT, size - pos)
    best_length = 0
    best_offset = 0
    best_short = False
    checked = 0
    for candidate in reversed(positions):
        distance = pos - candidate
        if distance > MAX_LONG_OFFSET:
            break
        checked += 1
        if checked > MAX_CHAIN:
            break
        length = 0
        while length < limit and plain[candidate + length] == plain[pos + length]:
            length += 1
        if length < MIN_MATCH:
            continue
        short = distance <= MAX_SHORT_OFFSET
        if (
            length > best_length
            or (length == best_length and short and not best_short)
        ):
            best_length = length
            best_offset = distance
            best_short = short
            if length == limit:
                break
    return best_offset, best_length


def compress_entry(plain: bytes) -> bytes:
    """Encode ``plain`` as a valid BZip mode-2 payload.

    Greedy LZ: literals, short repeats (offset <= 255) and 13-bit repeats
    (offset <= 8191); minimum match 2, maximum count 269. Deterministic. The
    output need not match Falcom's encoder byte-for-byte, only round-trip.
    """
    size = len(plain)
    writer = _BitWriter()
    writer.start()

    index: dict[int, list[int]] = {}
    pos = 0
    while pos < size:
        offset, length = _longest_match(plain, index, pos)
        if length >= MIN_MATCH:
            if offset <= MAX_SHORT_OFFSET:
                writer.bit(1)
                writer.bit(0)
                writer.u8(offset)
            else:
                writer.bit(1)
                writer.bit(1)
                writer.write_bits(offset, 13)
            writer.write_count(length)
        else:
            writer.bit(0)
            writer.u8(plain[pos])
            length = 1

        end = pos + length
        for insert in range(pos, end):
            if insert + 1 >= size:
                break
            key = plain[insert] | (plain[insert + 1] << 8)
            bucket = index.setdefault(key, [])
            bucket.append(insert)
            if len(bucket) > MAX_POSITIONS:
                del bucket[: len(bucket) // 2]
        pos = end

    writer.bit(1)
    writer.bit(1)
    writer.write_bits(0, 13)  # end-of-stream opcode

    stream = bytes(writer.data)
    if len(stream) > 0xFFFF:
        raise LzError(
            f"compressed stream is {len(stream)} bytes; the u16 stream_len field "
            "caps a single BZip mode-2 payload at 65535 stream bytes"
        )
    plain_size = size
    first_byte = plain[0] if plain else 0
    footer_offset = 16 + len(stream)
    return (
        struct.pack("<IIIH", footer_offset, plain_size, MODE, len(stream))
        + stream
        + b"\x00\x00"
        + bytes((TAG, first_byte))
        + b"\x00\x00"
    )


# ---------------------------------------------------------------------------
# CLI / fixtures
# ---------------------------------------------------------------------------

DISC1 = EXTRACT_DIR / "disc1" / "PSP_GAME" / "USRDIR" / "data_sc"
DT0001 = DISC1 / "map5" / "dt0001.dat"
PSELE_TXT = DISC1 / "text" / "psele.txt"
E0110_MC1 = DISC1 / "map4" / "e0110.mc1"


def _find_entry(container: Path, name: str) -> bytes:
    if not container.exists():
        raise FileNotFoundError(
            f"{container} is missing; run `python tools/extract.py 1 --prefix ...` first"
        )
    blob = container.read_bytes()
    for entry, payload in iter_container_payloads(blob):
        if entry.name == name:
            return payload
    raise LzError(f"entry {name!r} not found in {container}")


def _check_case(label: str, ok: bool, detail: str = "") -> bool:
    status = "PASS" if ok else "FAIL"
    print(f"[{status}] {label}{(': ' + detail) if detail else ''}")
    return ok


def run_check() -> int:
    ok = True
    try:
        payload = _find_entry(DT0001, "psele.txt")
        plain = decompress_entry(payload)
        expected = PSELE_TXT.read_bytes()
        digest = hashlib.sha256(plain).hexdigest()
        ok &= _check_case(
            "psele.txt: decompress matches data_sc/text/psele.txt",
            plain == expected,
            f"{len(plain)} bytes, sha256 {digest[:16]}",
        )
        recompressed = compress_entry(plain)
        ok &= _check_case(
            "psele.txt: decompress(compress(plain)) == plain",
            decompress_entry(recompressed) == plain,
            f"{len(payload)} -> {len(recompressed)} stored",
        )
    except (OSError, LzError) as exc:
        ok &= _check_case("psele.txt", False, str(exc))

    for name in ("ed6t1027.vag", "ed6t1033.vag"):
        try:
            payload = _find_entry(DT0001, name)
            plain = decompress_entry(payload)
            rebuilt = compress_entry(plain)
            roundtrip = decompress_entry(rebuilt)
            ok &= _check_case(
                f"{name}: decompress(compress(plain)) == plain",
                roundtrip == plain,
                f"{len(payload)} -> {len(rebuilt)} stored, {len(plain)} plain",
            )
        except (OSError, LzError) as exc:
            ok &= _check_case(name, False, str(exc))

    try:
        payload = _find_entry(E0110_MC1, "e0110.bin")
        plain = decompress_entry(payload)
        rebuilt = compress_entry(plain)
        roundtrip = decompress_entry(rebuilt)
        ok &= _check_case(
            "e0110.bin: decompress(compress(plain)) == plain",
            roundtrip == plain,
            f"{len(payload)} -> {len(rebuilt)} stored, {len(plain)} plain",
        )
    except (OSError, LzError) as exc:
        ok &= _check_case("e0110.bin", False, str(exc))

    print("all fixtures passed" if ok else "fixtures failed")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="run the fixture checks")
    sub = parser.add_subparsers(dest="command")
    decomp = sub.add_parser("decompress", help="decode a container entry payload")
    decomp.add_argument("input", type=Path)
    decomp.add_argument("output", type=Path)
    decomp.add_argument(
        "--size", type=int, default=None, help="optional expected plain size"
    )
    comp = sub.add_parser("compress", help="encode plain bytes as a payload")
    comp.add_argument("input", type=Path)
    comp.add_argument("output", type=Path)
    args = parser.parse_args(argv)

    if args.check:
        return run_check()
    if args.command == "decompress":
        payload = args.input.read_bytes()
        plain = decompress_entry(payload)
        if args.size is not None and len(plain) != args.size:
            raise LzError(
                f"{args.input}: decoded {len(plain)} bytes, --size says {args.size}"
            )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(plain)
        print(f"{args.input} -> {args.output}  {len(plain)} bytes")
        return 0
    if args.command == "compress":
        plain = args.input.read_bytes()
        payload = compress_entry(plain)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(payload)
        print(f"{args.input} -> {args.output}  {len(plain)} -> {len(payload)} bytes")
        return 0

    parser.print_help(sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
