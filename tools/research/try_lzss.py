import struct, sys

p = "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map5/dt0001.dat"
b = open(p, 'rb').read()
off, s1, s2 = 976, 661, 984
d = b[off:off+s1]
print("header:", d[:24].hex(' '), repr(d[:24]))
print("first 32:", [hex(x) for x in d[:32]])

def lzss(d, out_size):
    out = bytearray()
    i = 0
    while i < len(d) and len(out) < out_size:
        flags = d[i]; i += 1
        for bit in range(8):
            if i >= len(d) or len(out) >= out_size:
                break
            if flags & (1 << bit):
                out.append(d[i]); i += 1
            else:
                if i + 1 >= len(d):
                    break
                v = d[i] | (d[i+1] << 8); i += 2
                pos = v >> 4
                length = (v & 0xF) + 3
                if pos == 0:
                    # possibly end marker
                    continue
                start = len(out) - pos
                for k in range(length):
                    out.append(out[start + k] if start + k < len(out) else 0)
    return bytes(out)

# try skipping 8-byte header variants
for skip in range(0, 20):
    try:
        o = lzss(d[skip:], s2)
        if b"Estelle" in o:
            print("skip", skip, "OK len", len(o))
            print(repr(o[:200]))
            break
    except Exception as e:
        pass
