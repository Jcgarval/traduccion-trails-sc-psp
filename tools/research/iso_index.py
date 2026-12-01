import struct, sys, json, os

SECTOR = 2048

def read_dir(f, st_lba, st_size):
    f.seek(st_lba * SECTOR)
    data = f.read(st_size)
    entries = []
    i = 0
    while i < len(data):
        ln = data[i]
        if ln == 0:
            i = ((i // SECTOR) + 1) * SECTOR
            continue
        rec = data[i:i+ln]
        lba = struct.unpack_from('<I', rec, 2)[0]
        size = struct.unpack_from('<I', rec, 10)[0]
        flags = rec[25]
        name_len = rec[32]
        name = rec[33:33+name_len]
        if not (name_len == 1 and name in (b'\x00', b'\x01')):
            entries.append({"lba": lba, "size": size, "dir": bool(flags & 2),
                            "name": name.decode('ascii', 'replace')})
        i += ln
    return entries

def walk(f, lba, size, indent=0, out=None):
    for e in read_dir(f, lba, size):
        if e["dir"]:
            walk(f, e["lba"], e["size"], indent + 1, out)
        elif out is not None:
            out.append(e)

def index_iso(path):
    with open(path, 'rb') as f:
        f.seek(16 * SECTOR)
        pvd = f.read(SECTOR)
        root = pvd[156:156 + 34]
        lba = struct.unpack_from('<I', root, 2)[0]
        size = struct.unpack_from('<I', root, 10)[0]
        # per-directory listing
        result = {}
        def walk2(lba, size, prefix):
            entries = read_dir(f, lba, size)
            for e in entries:
                p = prefix + "/" + e["name"]
                if e["dir"]:
                    result[p + "/"] = {"lba": e["lba"], "size": e["size"], "dir": True}
                    walk2(e["lba"], e["size"], p)
                else:
                    result[p] = {"lba": e["lba"], "size": e["size"], "dir": False}
        walk2(lba, size, "")
        return result

if __name__ == "__main__":
    for disc in (1, 2):
        p = f"Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN)/Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN) (Disc {disc}).iso"
        idx = index_iso(p)
        with open(f"tools/index_disc{disc}.json", "w") as fh:
            json.dump(idx, fh, indent=0)
        print("disc", disc, "entries", len(idx))
