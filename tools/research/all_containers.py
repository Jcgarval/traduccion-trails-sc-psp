import json, struct, collections, sys

SECTOR = 2048
ISO = "Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN)/Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN) (Disc 1).iso"
idx = json.load(open("tools/index_disc1.json"))
EXTS = (".bcc", ".mcc", ".mce", ".mcp", ".mcl", ".mc1", ".mc2", ".mc3", ".mcz", ".dat", ".da2", ".pkc")
exts = collections.Counter()
examples = collections.defaultdict(list)
per_container = collections.Counter()
with open(ISO, 'rb') as f:
    for k, v in idx.items():
        if v["dir"] or not k.endswith(EXTS):
            continue
        f.seek(v["lba"] * SECTOR)
        head = f.read(16 + 32 * 64)
        if len(head) < 20:
            continue
        n = struct.unpack_from('<I', head, 0)[0]
        if n <= 0 or n > 64 or n * 32 + 16 > v["size"]:
            exts["<not-container>"] += 1
            examples["<not-container>"].append((k, n))
            continue
        for i in range(n):
            off = 16 + i * 32
            nm = head[off:off+16].split(b'\x00')[0].decode('latin-1')
            e = nm.rsplit('.', 1)[-1].lower() if '.' in nm else '<none>'
            exts[e] += 1
            if len(examples[e]) < 3:
                examples[e].append((k, nm))
print("ext:", exts.most_common(30))
for e in exts:
    if e in ("<not-container>",):
        continue
    print(f"  .{e:<8} {exts[e]:>5}  {examples[e][:3]}")
print("not containers:", len(examples["<not-container>"]), examples["<not-container>"][:10])
