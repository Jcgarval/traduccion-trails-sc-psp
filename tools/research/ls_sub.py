import json, sys
disc = int(sys.argv[1]) if len(sys.argv) > 1 else 1
sub = sys.argv[2] if len(sys.argv) > 2 else "/PSP_GAME/USRDIR/data_sc/text"
idx = json.load(open(f"tools/index_disc{disc}.json"))
rows = []
for k, v in idx.items():
    if k.startswith(sub) and not v["dir"]:
        rows.append((k, v["size"], v["lba"]))
rows.sort()
print(len(rows), "files")
for k, s, l in rows:
    print(f"{s:>10}  lba={l:<8} {k}")
