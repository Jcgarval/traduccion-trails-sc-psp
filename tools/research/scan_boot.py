import json, os, re, sys
SECTOR = 2048
ISO = "Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN)/Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN) (Disc 1).iso"
idx = json.load(open("tools/index_disc1.json"))
targets = [k for k in idx if k in (
    "/PSP_GAME/SYSDIR/BOOT.BIN",
    "/PSP_GAME/SYSDIR/EBOOT.BIN",
)]
pat = re.compile(rb"[A-Za-z][A-Za-z0-9 ,.!?'\-]{30,}")
with open(ISO, 'rb') as f:
    for k in targets:
        v = idx[k]
        f.seek(v["lba"] * SECTOR)
        b = f.read(v["size"])
        runs = pat.findall(b)
        print("==", k, len(b), "runs:", len(runs))
        for r in runs[:15]:
            print("   ", r[:100])
