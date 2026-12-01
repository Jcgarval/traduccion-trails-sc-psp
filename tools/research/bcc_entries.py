import json, struct, collections, sys

SECTOR = 2048
ISO = "Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN)/Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN) (Disc 1).iso"
idx = json.load(open("tools/index_disc1.json"))

exts = collections.Counter()
examples = {}
suspicious = []
total = 0
with open(ISO, 'rb') as f:
    for k, v in idx.items():
        if v["dir"] or not k.endswith((".bcc",)):
            continue
        total += 1
        f.seek(v["lba"] * SECTOR)
        head = f.read(16 + 32 * 64)
        n = struct.unpack_from('<I', head, 0)[0]
        if n <= 0 or n > 64:
            suspicious.append((k, n))
            continue
        for i in range(n):
            off = 16 + i * 32
            nm = head[off:off+16].split(b'\x00')[0].decode('latin-1')
            e = nm.rsplit('.', 1)[-1].lower() if '.' in nm else '<none>'
            exts[e] += 1
            examples.setdefault(e, []).append((k, nm))
print("bcc files parsed:", total)
for e, c in exts.most_common(20):
    print(f"  .{e:<8} {c:>5}   e.g. {examples[e][0][1]} in {examples[e][0][0]}")
print("suspicious:", suspicious[:5], "count", len(suspicious))
