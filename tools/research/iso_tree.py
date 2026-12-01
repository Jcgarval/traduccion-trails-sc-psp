import struct, sys

def read_dir(f, st_lba, st_size):
    f.seek(st_lba * 2048)
    data = f.read(st_size)
    entries = []
    i = 0
    while i < len(data):
        ln = data[i]
        if ln == 0:
            i = ((i // 2048) + 1) * 2048
            continue
        rec = data[i:i+ln]
        lba = struct.unpack_from('<I', rec, 2)[0]
        size = struct.unpack_from('<I', rec, 10)[0]
        flags = rec[25]
        name_len = rec[32]
        name = rec[33:33+name_len]
        if not (name_len == 1 and name in (b'\x00', b'\x01')):
            entries.append((lba, size, flags, name.decode('ascii', 'replace')))
        i += ln
    return entries

for disc in (1, 2):
    p = f"Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN)/Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN) (Disc {disc}).iso"
    print("=" * 30, "DISC", disc)
    with open(p, 'rb') as f:
        f.seek(16 * 2048)
        pvd = f.read(2048)
        root = pvd[156:156+34]
        lba = struct.unpack_from('<I', root, 2)[0]
        size = struct.unpack_from('<I', root, 10)[0]

        def walk(lba, size, depth, prefix=""):
            for (lba2, size2, flags, name) in read_dir(f, lba, size):
                if name in ('.', '..'):
                    continue
                isdir = bool(flags & 2)
                print(f"{prefix}{name}{'/' if isdir else ''} ({size2})")
                if isdir and depth < 4:
                    walk(lba2, size2, depth + 1, prefix + "  ")
        walk(lba, size, 0)
