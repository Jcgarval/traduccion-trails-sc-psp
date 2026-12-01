import json, struct, sys, os
SECTOR = 2048
ISO_DIR = "Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN)"
path = f"{ISO_DIR}/Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN) (Disc 1).iso"
idx = json.load(open("tools/index_disc1.json"))
targets = [
    "/PSP_GAME/USRDIR/data_sc/text/t_name._dt",
    "/PSP_GAME/USRDIR/data_sc/text/t_item._dt",
    "/PSP_GAME/USRDIR/data_sc/text/psele.txt",
    "/PSP_GAME/USRDIR/data.lst",
]
with open(path, 'rb') as f:
    for t in targets:
        v = idx[t]
        f.seek(v["lba"] * SECTOR)
        d = f.read(min(v["size"], 1200))
        print("=" * 20, t, v["size"])
        print(d[:400])
        print("hex:", d[:64].hex())
        # printable ratio
        printable = sum(1 for b in d if 32 <= b < 127 or b in (9, 10, 13))
        print("printable ratio:", printable / len(d))
