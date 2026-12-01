import glob, os, sys

d = "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/text"
for p in sorted(glob.glob(d + "/*")):
    b = open(p, 'rb').read()
    ascii_runs = []
    start = None
    for i, ch in enumerate(b):
        if 32 <= ch < 127:
            if start is None:
                start = i
        else:
            if start is not None and i - start >= 4:
                ascii_runs.append((start, b[start:i].decode('ascii')))
            start = None
    print("=" * 20, os.path.basename(p), len(b))
    print(" first 32 bytes:", b[:32].hex())
    print(" ascii runs:", ascii_runs[:6])
