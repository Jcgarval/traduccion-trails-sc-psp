import sys

p = sys.argv[1]
b = open(p, 'rb').read()
print("len", len(b))
print(b[:80].hex(' '))
print(repr(b[:80]))
print("--- around 2860")
print(repr(b[2840:2960]))
print(b[2840:2960].hex(' '))
