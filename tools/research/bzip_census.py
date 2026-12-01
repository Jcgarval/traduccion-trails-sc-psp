"""Census of the 14-byte BZip framing across containers, and trailer analysis."""

import struct, sys, zlib, collections, binascii

sys.path.insert(0, "tools/research")
from bzip_try import decomp_mode1, decomp_mode2  # noqa: E402

CONTAINERS = [
    "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map5/dt0001.dat",
    "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map4/e0110.mc1",
    "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/battle2/30002d05.bcc",
    "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/start.dat",
]


def decompress_entry(payload):
    end, plain, mode, slen = struct.unpack_from("<IIIH", payload, 0)
    if mode not in (1, 2):
        raise ValueError(f"mode {mode}")
    if end != 14 + slen + 2:
        raise ValueError(f"end mismatch {end} != {14+slen+2}")
    stream = payload[14 : 14 + slen]
    fn = decomp_mode2 if mode == 2 else decomp_mode1
    out = fn(stream, 0, limit=plain + 64)[:plain]
    return out, mode, slen, payload[end:]


def entries(path):
    b = open(path, "rb").read()
    n = struct.unpack_from("<I", b, 0)[0]
    for i in range(n):
        base = 16 + i * 32
        name = b[base : base + 16].split(b"\x00")[0].decode("ascii", "replace")
        off, s1, s2 = struct.unpack_from("<III", b, base + 16)
        yield name, b[off : off + s1], s2


def checksums(data):
    return {
        "sum8": sum(data) & 0xFFFF,
        "crc32lo": zlib.crc32(data) & 0xFFFF,
        "crc32hi": (zlib.crc32(data) >> 16) & 0xFFFF,
        "crc_hqx": binascii.crc_hqx(data, 0),
        "adler": zlib.adler32(data) & 0xFFFF,
    }


def main():
    stats = collections.Counter()
    trailers = collections.Counter()
    pairs = []
    for path in CONTAINERS:
        ok = bad = 0
        for name, payload, plain in entries(path):
            if not plain:
                stats["raw"] += 1
                continue
            try:
                out, mode, slen, tail = decompress_entry(payload)
            except Exception as exc:
                stats[f"FAIL:{path.split('/')[-1]}"] += 1
                if bad < 3:
                    print("  fail", name, exc)
                bad += 1
                continue
            if len(out) != plain:
                print("  size", name, len(out), plain)
                bad += 1
                continue
            ok += 1
            stats[f"mode{mode}"] += 1
            trailers[tail.hex()] += 1
            pairs.append((name, out, tail))
        print(f"{path.split('/')[-1]}: ok={ok} bad={bad}")
    print("stats:", dict(stats))
    print("distinct trailers:", len(trailers), list(trailers.items())[:10])

    # Try to explain the 4-byte trailer as a checksum of the plain data
    print("\ntrailer vs checksums (first 8 entries with >=2-byte tail):")
    for name, out, tail in pairs[:8]:
        cs = checksums(out)
        print(f"  {name:<16} tail={tail.hex()} sum8={cs['sum8']:04x} "
              f"crc32lo={cs['crc32lo']:04x} crc32hi={cs['crc32hi']:04x} "
              f"hqx={cs['crc_hqx']:04x} adler={cs['adler']:04x} len={len(out)}")


if __name__ == "__main__":
    main()
