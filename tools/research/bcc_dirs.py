import json, collections
for disc in (1,2):
    idx = json.load(open(f"tools/index_disc{disc}.json"))
    c = collections.Counter()
    for k, v in idx.items():
        if v["dir"]:
            continue
        e = k.rsplit('.', 1)[-1].lower()
        if e in ("bcc","dat","txt","_dt","dt2","da2","pkc"):
            c[(e, k.rsplit("/",1)[0])] += 1
    print("DISC", disc)
    for (e, d), n in sorted(c.items(), key=lambda x: (x[0][0], -x[1]))[:40]:
        print(f"  .{e:<4} {n:>5}  {d}")
