import json, collections
idx = json.load(open("tools/index_disc1.json"))
dirs = collections.Counter()
bydir = collections.defaultdict(list)
for k, v in idx.items():
    if v["dir"]:
        continue
    d = k.rsplit("/", 1)[0]
    dirs[d] += 1
    bydir[d].append((k.rsplit("/", 1)[-1], v["size"]))
for d, c in sorted(dirs.items(), key=lambda x: -x[1])[:25]:
    print(f"{c:>6}  {d}")
print()
for d in [x for x in dirs if "map4" in x or "map5" in x or "map3" in x][:6]:
    print("==", d)
    for n, s in sorted(bydir[d])[:8]:
        print("   ", n, s)
