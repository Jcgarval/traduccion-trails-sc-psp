"""Decompress the map4 event bundle and dump readable strings."""

import struct, sys, re

sys.path.insert(0, "tools/research")
from bzip_try import decomp_mode2  # noqa: E402

P = "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map4/e0110.mc1"


def entries(path):
    b = open(path, "rb").read()
    n = struct.unpack_from("<I", b, 0)[0]
    for i in range(n):
        base = 16 + i * 32
        name = b[base : base + 16].split(b"\x00")[0].decode("ascii", "replace")
        off, s1, s2 = struct.unpack_from("<III", b, base + 16)
        yield name, b[off : off + s1], s1, s2


def dec(payload, plain):
    end, plain_sz, mode, slen = struct.unpack_from("<IIIH", payload, 0)
    assert mode == 2 and plain_sz == plain, (mode, plain_sz, plain)
    return decomp_mode2(payload[14 : 14 + slen], 0, limit=plain + 64)[:plain]


for name, payload, s1, s2 in entries(P):
    if not s2:
        continue
    out = dec(payload, s2)
    print(f"{name:<16} {s1:>7} -> {s2:>7}  head={out[:16]!r}")
    if name.endswith(".bin"):
        open("work/e0110.bin.dec", "wb").write(out)

data = open("work/e0110.bin.dec", "rb").read()
print("\nlen", len(data))
runs = re.findall(rb"[ -~]{6,}", data)
print("ascii runs:", len(runs))
for r in runs[:40]:
    print("  ", r[:90])
