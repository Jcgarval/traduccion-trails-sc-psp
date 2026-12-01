import json, collections
for disc in (1, 2):
    idx = json.load(open(f"tools/index_disc{disc}.json"))
    ext = collections.Counter()
    size = collections.Counter()
    for k, v in idx.items():
        if v["dir"]:
            continue
        e = k.rsplit('.', 1)[-1].lower()
        ext[e] += 1
        size[e] += v["size"]
    print("DISC", disc, "files:", sum(ext.values()), "bytes:", sum(size.values()))
    for e, c in ext.most_common(30):
        print(f"  .{e:<6} {c:>6}  {size[e]/1e6:8.1f} MB")
