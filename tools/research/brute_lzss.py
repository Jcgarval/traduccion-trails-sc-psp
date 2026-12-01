import struct, itertools, sys

p = "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map5/dt0001.dat"
b = open(p, 'rb').read()
off, s1, s2 = 976, 661, 984
d = b[off:off+s1]
expected = open("work/extracted/disc1/PSP_GAME/USRDIR/data_sc/text/psele.txt", "rb").read()
print("expected len", len(expected), expected[:20])

def dec(data, out_size, skip, msb_first, literal_on_one, layout, minlen, off_extra, init_window):
    out = bytearray(init_window)
    i = skip
    n = len(data)
    guard = 0
    while i < n and len(out) - len(init_window) < out_size and guard < 100000:
        guard += 1
        flags = data[i]; i += 1
        for k in range(8):
            if i >= n or len(out) - len(init_window) >= out_size:
                break
            bit = (flags >> (7 - k)) & 1 if msb_first else (flags >> k) & 1
            is_lit = (bit == 1) if literal_on_one else (bit == 0)
            if is_lit:
                out.append(data[i]); i += 1
            else:
                if i + 1 >= n:
                    break
                a, c = data[i], data[i+1]; i += 2
                if layout == 0:
                    pos = a | ((c & 0xF0) << 4); ln = (c & 0x0F) + minlen
                elif layout == 1:
                    pos = (a << 4) | (c >> 4); ln = (c & 0x0F) + minlen
                elif layout == 2:
                    pos = a | ((c & 0x0F) << 8); ln = (c >> 4) + minlen
                else:
                    pos = (a << 4) | (c & 0x0F); ln = (c >> 4) + minlen
                pos += off_extra
                start = len(out) - pos
                if start < 0:
                    return None
                try:
                    for j in range(ln):
                        out.append(out[start + j])
                except IndexError:
                    return None
    return bytes(out[len(init_window):])

found = []
for skip in (0, 4, 8, 12, 16):
    for msb in (0, 1):
        for lit1 in (0, 1):
            for layout in range(4):
                for minlen in (2, 3):
                    for off_extra in (0, 1):
                        for init in (b"", b"\x00" * 64):
                            o = dec(d, s2, skip, msb, lit1, layout, minlen, off_extra, init)
                            if o and o[:8] == b"[Estelle":
                                found.append((skip, msb, lit1, layout, minlen, off_extra, len(init)))
                                print("FOUND", found[-1], o[:60])
print("total found", len(found))
