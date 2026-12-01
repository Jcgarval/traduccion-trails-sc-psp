import json, collections
idx = json.load(open("tools/index_disc1.json"))
names = collections.Counter()
for k, v in idx.items():
    if v["dir"]:
        continue
    if k.endswith(".bcc"):
        names[k.split("/")[-1][:6]] += 1
print("bcc name prefixes:", names.most_common(20))
# list map4 non-mc* extensions
exts = collections.Counter()
samples = collections.defaultdict(list)
for k, v in idx.items():
    if v["dir"] or not k.startswith("/PSP_GAME/USRDIR/data_sc/map4/"):
        continue
    e = k.rsplit('.', 1)[-1]
    exts[e] += 1
    if len(samples[e]) < 4:
        samples[e].append((k.split('/')[-1], v["size"]))
print(dict(exts))
for e, s in samples.items():
    print(e, s)
