import os, re, sys, collections

root = sys.argv[1] if len(sys.argv) > 1 else "work/extracted"
pat = re.compile(rb"[A-Za-z][A-Za-z0-9 ,.'!?\-:;\"()]{24,}")
res = []
for dirpath, dirnames, filenames in os.walk(root):
    for fn in filenames:
        p = os.path.join(dirpath, fn)
        try:
            b = open(p, 'rb').read()
        except OSError:
            continue
        runs = pat.findall(b)
        if runs:
            res.append((len(runs), len(b), p, runs[:2]))
res.sort(reverse=True)
for n, s, p, sample in res[:30]:
    print(f"{n:>6} runs  {s:>9}  {p}")
    for x in sample:
        print("        ", x[:90])
