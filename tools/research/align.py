import sys

p = "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map5/dt0001.dat"
b = open(p, 'rb').read()
off, s1, s2 = 976, 661, 984
c = b[off + 16:off + s1]          # payload after 16-byte header
t = open("work/extracted/disc1/PSP_GAME/USRDIR/data_sc/text/psele.txt", "rb").read()

# LCS alignment (O(n*m) = 645*984 ok)
n, m = len(c), len(t)
# dp with direction
import numpy as np
dp = np.zeros((n + 1, m + 1), dtype=np.int32)
for i in range(n - 1, -1, -1):
    ci = c[i]
    row = dp[i]
    nxt = dp[i + 1]
    for j in range(m - 1, -1, -1):
        if ci == t[j]:
            row[j] = nxt[j + 1] + 1
        else:
            row[j] = row[j + 1] if row[j + 1] > nxt[j] else nxt[j]

i = j = 0
segs = []  # (cseg, tseg)
while i < n and j < m:
    if c[i] == t[j]:
        # extend literal run
        ci, tj = i, j
        while i < n and j < m and c[i] == t[j]:
            i += 1; j += 1
        segs.append((c[ci:i], t[tj:j], 'lit'))
    else:
        # decide
        if dp[i + 1][j] >= dp[i][j + 1]:
            ci = i
            i += 1
            segs.append((c[ci:i], b'', 'ctl'))
        else:
            tj = j
            j += 1
            segs.append((b'', t[tj:j], 'miss'))
print("segments:", len(segs))
for cs, ts, kind in segs[:60]:
    print(f"{kind:>4} C={cs!r:<24} T={ts!r}")
