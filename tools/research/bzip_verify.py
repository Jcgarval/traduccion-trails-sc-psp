"""Verify the discovered Falcom BZip framing across many container entries.

Header (little endian), then the stream:
    u32  end_of_stream + 2      (i.e. 14 + stream_len + 2)
    u32  plain_size
    u32  mode                   2 = BZip mode 2 (1 = mode 1, not yet seen)
    u16  stream_len
    u8   stream[stream_len]
    u8   trailer[2]
"""

import struct, hashlib, sys, collections

sys.path.insert(0, "tools/research")
from bzip_try import decomp_mode1, decomp_mode2  # noqa: E402

P = "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map5/dt0001.dat"


def decompress_entry(payload):
    if len(payload) < 14:
        raise ValueError("short")
    end, plain, mode, slen = struct.unpack_from("<IIIH", payload, 0)
    if mode not in (1, 2):
        raise ValueError(f"mode {mode}")
    if end != 14 + slen + 2:
        raise ValueError(f"end {end} != 14+{slen}+2")
    stream = payload[14 : 14 + slen]
    out = (decomp_mode2 if mode == 2 else decomp_mode1)(stream, 0)
    out = out[:plain]
    return out, mode, slen, end, payload[end:]


def entries(path):
    b = open(path, "rb").read()
    n = struct.unpack_from("<I", b, 0)[0]
    for i in range(n):
        base = 16 + i * 32
        name = b[base : base + 16].split(b"\x00")[0].decode("ascii", "replace")
        off, s1, s2 = struct.unpack_from("<III", b, base + 16)
        yield name, b[off : off + s1], s1, s2


def main():
    stats = collections.Counter()
    problems = []
    sample = []
    for name, payload, s1, s2 in entries(P):
        if not s2:
            stats["raw"] += 1
            continue
        try:
            out, mode, slen, end, trailer = decompress_entry(payload)
        except Exception as exc:
            problems.append((name, "parse", str(exc)))
            continue
        if len(out) != s2:
            problems.append((name, "size", f"{len(out)} != {s2}"))
            continue
        stats[f"mode{mode}"] += 1
        stats[f"trailer{trailer.hex()}"] += 1
        sample.append((name, mode, s1, s2, out[:40]))
    for line in sample[:4]:
        print(line)
    print(dict(stats))
    print("problems:", problems[:10])

    # exact hash check on the known pair
    for name, payload, s1, s2 in entries(P):
        if name == "psele.txt":
            out, *_ = decompress_entry(payload)
            exp = open(
                "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/text/psele.txt", "rb"
            ).read()
            print("psele equal:", out == exp, hashlib.sha256(out).hexdigest()[:16])
            print("trailer:", payload[14 + struct.unpack_from('<H', payload, 12)[0]:].hex(" "))


if __name__ == "__main__":
    main()
