"""What are the 4 bytes after each framed stream? Correlate with content."""

import struct, sys, collections

sys.path.insert(0, "tools/research")
from bzip_try import decomp_mode2  # noqa: E402

PATHS = [
    "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map5/dt0001.dat",
    "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map4/e0110.mc1",
    "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/start.dat",
]


def entries(path):
    b = open(path, "rb").read()
    n = struct.unpack_from("<I", b, 0)[0]
    for i in range(n):
        base = 16 + i * 32
        name = b[base : base + 16].split(b"\x00")[0].decode("ascii", "replace")
        off, s1, s2 = struct.unpack_from("<III", b, base + 16)
        yield name, b[off : off + s1], s2


rows = []
for path in PATHS:
    for name, payload, plain in entries(path):
        if not plain or len(payload) < 20:
            continue
        end, plain_sz, mode, slen = struct.unpack_from("<IIIH", payload, 0)
        if mode != 2:
            continue
        stream = payload[14 : 14 + slen]
        out = decomp_mode2(stream, 0, limit=plain_sz + 64)[:plain_sz]
        footer = payload[end:]
        rows.append((name, len(out), len(stream), footer, out))

print("entries:", len(rows))
c = collections.Counter(r[3] for r in rows)
print("distinct footers:", len(c))
for f, n in c.most_common(6):
    ex = next(r[0] for r in rows if r[3] == f)
    print(f"  {f.hex(' ')}  x{n}  e.g. {ex}")

# hypotheses for byte 1 of the footer
tests = {
    "plain[0]": lambda o: o[0],
    "plain[-1]": lambda o: o[-1],
    "len(plain)&0xFF": lambda o: len(o) & 0xFF,
    "len(plain)>>8": lambda o: (len(o) >> 8) & 0xFF,
    "sum8(plain)": lambda o: sum(o) & 0xFF,
}
for label, fn in tests.items():
    hits = sum(1 for _, _, _, f, o in rows if f[1] == fn(o))
    print(f"{label:<18} matches {hits}/{len(rows)}")

print("\nsample:")
for name, lp, ls, f, o in rows[:12]:
    print(f"  {name:<14} plain={lp:<6} stream={ls:<5} footer={f.hex(' ')} "
          f"p0={o[0]:02x} p-1={o[-1]:02x} s-1={o[-1]:02x}")

# relationship between footer byte1 and the *stream* bytes
for label, idx in (("stream[-1]", -1), ("stream[0]", 0)):
    hits = 0
    for path in PATHS:
        for name, payload, plain in entries(path):
            if not plain or len(payload) < 20:
                continue
            end, plain_sz, mode, slen = struct.unpack_from("<IIIH", payload, 0)
            if mode != 2:
                continue
            s = payload[14 : 14 + slen]
            f = payload[end:]
            if f[1] == s[idx]:
                hits += 1
    print(f"footer[1] == {label}: {hits}")
