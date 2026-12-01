import sys
p = sys.argv[1]
b = open(p, 'rb').read()
needle = (sys.argv[2] if len(sys.argv) > 2 else "Estelle").encode()
i = 0
n = 0
while True:
    i = b.find(needle, i)
    if i < 0:
        break
    print(f"--- at {i} (0x{i:x})")
    print(repr(b[max(0, i-300):i+500]))
    i += 1
    n += 1
    if n >= 3:
        break
