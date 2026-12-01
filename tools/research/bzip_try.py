"""Probe: implement Falcom BZip modes 1 and 2 (from falcompress's documented
algorithm) and test every start offset of the known pair.

Reference semantics:
  mode2: bit flags read from the HIGH byte of each little-endian u16; 0 = literal
         byte, 10 = (offset u8, count), 11 = (13-bit opcode: 0 = end,
         1 = constant run, else offset+count)
  mode1: byte-oriented prefix codes 00xnnnnn / 010xnnnn / 011nnnnn / 1nnooooo
"""

import struct

P = "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map5/dt0001.dat"


class Bits:
    def __init__(self, data, pos):
        self.data = data
        self.pos = pos
        self.bits = 0
        self.nextbit = 0

    def bit(self):
        if self.nextbit == 0:
            if self.pos + 1 >= len(self.data):
                raise EOFError
            self.bits = self.data[self.pos] | (self.data[self.pos + 1] << 8)
            self.pos += 2
            self.nextbit = 1
        v = (self.bits & self.nextbit) != 0
        self.nextbit <<= 1
        if self.nextbit > 0x8000:
            self.nextbit = 0
        return v

    def bits_n(self, n):
        x = 0
        for _ in range(n % 8):
            x = (x << 1) | int(self.bit())
        for _ in range(n // 8):
            x = (x << 8) | self.u8()
        return x

    def u8(self):
        if self.pos >= len(self.data):
            raise EOFError
        v = self.data[self.pos]
        self.pos += 1
        return v

    def read_count(self):
        b = self.bit
        if b():
            return 2
        if b():
            return 3
        if b():
            return 4
        if b():
            return 5
        if b():
            return 6 + self.bits_n(3)
        return 14 + self.bits_n(8)


def copy_from(out, n, off):
    if off <= 0 or off > len(out):
        raise ValueError(f"bad backref off={off} at out={len(out)} n={n}")
    for _ in range(n):
        out.append(out[-off])


def decomp_mode2(data, start, limit=4096):
    b = Bits(data, start)
    # Rust: renew_bits() then nextbit <<= 8, so the low byte of each u16 is
    # skipped and the high byte supplies 8 flags, LSB first.
    b.bits = data[b.pos] | (data[b.pos + 1] << 8)
    b.pos += 2
    b.nextbit = 0x100
    out = bytearray()
    while len(out) < limit:
        if not b.bit():
            out.append(b.u8())
        elif not b.bit():
            off = b.bits_n(8)
            n = b.read_count()
            copy_from(out, n, off)
        else:
            op = b.bits_n(13)
            if op == 0:
                return bytes(out)
            if op == 1:
                n = b.bits_n(12) if b.bit() else b.bits_n(4)
                out.extend([b.u8()] * (14 + n))
            else:
                n = b.read_count()
                copy_from(out, n, op)
    return bytes(out)


def decomp_mode1(data, start, limit=4096):
    out = bytearray()
    pos = start
    last_o = 0
    while pos < len(data):
        c = data[pos]
        pos += 1
        if c >> 6 == 0b00:
            x = (c >> 5) & 1
            n = c & 0x1F
            if x:
                n = (n << 8) | data[pos]
                pos += 1
            out += data[pos : pos + n]
            pos += n
        elif c >> 5 == 0b010:
            x = (c >> 4) & 1
            n = c & 0x0F
            if x:
                n = (n << 8) | data[pos]
                pos += 1
            out.extend([data[pos]] * (4 + n))
            pos += 1
        elif c >> 5 == 0b011:
            n = c & 0x1F
            copy_from(out, n, last_o)
        else:  # 1nnooooo
            n = (c >> 5) & 0x3
            last_o = ((c & 0x1F) << 8) | data[pos]
            pos += 1
            copy_from(out, 4 + n, last_o)
        if len(out) > limit:
            break
    return bytes(out)


def main():
    b = open(P, "rb").read()
    n = struct.unpack_from("<I", b, 0)[0]
    payload = None
    for i in range(n):
        base = 16 + i * 32
        name = b[base : base + 16].split(b"\x00")[0].decode()
        off, s1, s2 = struct.unpack_from("<III", b, base + 16)
        if name == "psele.txt":
            payload = b[off : off + s1]
    expected = open(
        "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/text/psele.txt", "rb"
    ).read()

    print("payload", len(payload), "header", struct.unpack_from("<4I", payload, 0))
    print("tail", payload[-8:].hex(" "), struct.unpack_from("<2I", payload, len(payload) - 8))
    hits = []
    for start in range(0, len(payload)):
        for name, fn in (("m1", decomp_mode1), ("m2", decomp_mode2)):
            try:
                out = fn(payload, start)
            except Exception:
                continue
            if out[:8] == expected[:8]:
                hits.append((start, name, len(out)))
                print("HIT", start, name, out[:60])
    print("hits:", hits)


if __name__ == "__main__":
    main()
