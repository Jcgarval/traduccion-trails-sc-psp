import json, struct, collections, sys
SECTOR = 2048
ISO = "Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN)/Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN) (Disc 1).iso"
idx = json.load(open("tools/index_disc1.json"))
rows = []
with open(ISO, 'rb') as f:
    for k, v in idx.items():
        if v["dir"] or not k.endswith(".mc1"):
            continue
        f.seek(v["lba"] * SECTOR)
        head = f.read(16 + 32 * 64)
        n = struct.unpack_from('<I', head, 0)[0]
        names = []
        for i in range(min(n, 64)):
            off = 16 + i * 32
            nm = head[off:off+16].split(b'\x00')[0].decode('latin-1')
            names.append(nm)
        rows.append((k, names))
# summarize by map name prefix
cnt = collections.Counter()
for k, names in rows:
    base = k.split('/')[-1].split('.')[0]
    key = tuple(sorted(set(nm.split('.')[-1] for nm in names)))
    cnt[(base[0], key)] += 1
for (ch, key), c in cnt.most_common(20):
    print(ch, c, key)
print()
# print maps whose entries include txt/_dt
for k, names in rows:
    if any(nm.endswith(('.txt', '._dt')) for nm in names):
        print(k, names)
