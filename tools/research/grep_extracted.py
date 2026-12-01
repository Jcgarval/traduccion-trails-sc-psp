import os, sys, collections

root = sys.argv[1] if len(sys.argv) > 1 else "work/extracted"
needle = (sys.argv[2] if len(sys.argv) > 2 else "Estelle").encode()
hits = []
for dirpath, dirnames, filenames in os.walk(root):
    for fn in filenames:
        p = os.path.join(dirpath, fn)
        try:
            b = open(p, 'rb').read()
        except OSError:
            continue
        c = b.count(needle)
        if c:
            hits.append((c, p, len(b)))
hits.sort(reverse=True)
for c, p, s in hits[:40]:
    print(f"{c:>6}  {s:>10}  {p}")
print("files with hits:", len(hits))
