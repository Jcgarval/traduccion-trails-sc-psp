import json, struct, sys, collections

SECTOR = 2048
ISO_DIR = "Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN)"
disc = 1
path = f"{ISO_DIR}/Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN) (Disc {disc}).iso"
idx = json.load(open(f"tools/index_disc{disc}.json"))

# build lba -> file map for file extents
ranges = []
for k, v in idx.items():
    if not v["dir"]:
        ranges.append((v["lba"] * SECTOR, v["size"], k))
ranges.sort()

needle = sys.argv[1].encode() if len(sys.argv) > 1 else b"Bracer"
hits = collections.Counter()
first = {}
with open(path, "rb") as f:
    filesize = f.seek(0, 2)
    pos_base = 0
    CH = 1 << 24
    while pos_base < filesize:
        f.seek(pos_base)
        chunk = f.read(CH)
        start = 0
        while True:
            i = chunk.find(needle, start)
            if i < 0:
                break
            g = pos_base + i
            # find file containing g
            lo, hi = 0, len(ranges) - 1
            found = None
            while lo <= hi:
                mid = (lo + hi) // 2
                s, sz, k = ranges[mid]
                if g < s:
                    hi = mid - 1
                elif g >= s + sz:
                    lo = mid + 1
                else:
                    found = k
                    break
            key = found or "<gap>"
            hits[key] += 1
            first.setdefault(key, g)
            start = i + 1
        pos_base += len(chunk) - len(needle)
for k, c in hits.most_common(25):
    print(f"{c:>6}  {k}")
