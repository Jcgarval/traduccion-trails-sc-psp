import struct, sys, hashlib, json

def entries(path):
    b = open(path, "rb").read()
    n = struct.unpack_from("<I", b, 0)[0]
    out = []
    for i in range(n):
        base = 16 + i * 32
        name = b[base:base+16].split(b"\x00")[0].decode("ascii", "replace")
        off, s1, s2 = struct.unpack_from("<III", b, base+16)
        out.append((name, b[off:off+s1], s1, s2))
    return out

def show(name, data, limit=None):
    d = data if limit is None else data[:limit]
    print(f"--- {name} ({len(data)} bytes)")
    print("hex:", d.hex(" "))
    print("asc:", "".join(chr(x) if 32 <= x < 127 else "." for x in d))

target = "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map4/e0110.mc1"
for name, payload, s1, s2 in entries(target):
    if name.endswith(".txt"):
        show(name, payload)
        hdr = struct.unpack_from("<4I", payload, 0)
        print("hdr:", hdr, "| s1", s1, "s2", s2, "| s1-hdr0", s1-hdr[0])
        tail = payload[-24:]
        print("tail hex:", tail.hex(" "))
        print("tail ints:", struct.unpack_from("<6I", payload, len(payload)-24))
        print()
