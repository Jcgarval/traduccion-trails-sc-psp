import struct, hashlib, sys

p = "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map5/dt0001.dat"
b = open(p, "rb").read()
n = struct.unpack_from("<I", b, 0)[0]
entry = None
for i in range(n):
    base = 16 + i * 32
    name = b[base:base+16].split(b"\x00")[0].decode()
    off, s1, s2 = struct.unpack_from("<III", b, base+16)
    if name == "psele.txt":
        entry = (off, s1, s2)
        break
off, s1, s2 = entry
c = b[off:off+s1]
t = open("work/extracted/disc1/PSP_GAME/USRDIR/data_sc/text/psele.txt", "rb").read()
print("compressed", len(c), hashlib.sha256(c).hexdigest()[:16])
print("plain     ", len(t), hashlib.sha256(t).hexdigest()[:16])
print()
print("C:", c[:80].hex(" "))
print("C:", "".join(chr(x) if 32 <= x < 127 else "." for x in c[:80]))
print("T:", t[:80].hex(" "))
print("T:", "".join(chr(x) if 32 <= x < 127 else "." for x in t[:80]))
print()
# Byte value census of the compressed stream
import collections
cnt = collections.Counter(c)
print("top bytes:", [(hex(k), v) for k, v in cnt.most_common(12)])
print("bytes >=0x80:", sum(v for k, v in cnt.items() if k >= 0x80))
print("uniq:", len(cnt))
