import json, sys

disc = int(sys.argv[1]) if len(sys.argv) > 1 else 1
idx = json.load(open(f"tools/index_disc{disc}.json"))
# print directory tree of USRDIR/data_sc only, depth-limited
prefix = "/PSP_GAME/USRDIR/data_sc"
seen = {}
for k, v in idx.items():
    if not k.startswith(prefix):
        continue
    parts = k[len(prefix):].strip("/").split("/")
    if v["dir"]:
        depth = len(parts) - 1
        if depth <= 1:
            print("  " * depth + parts[-1] + "/", v["size"])
