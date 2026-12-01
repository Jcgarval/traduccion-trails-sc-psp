import struct, sys, os

def read_dir(f, st_lba, st_size):
    f.seek(st_lba * 2048)
    data = f.read(st_size)
    entries = []
    i = 0
    while i < len(data):
        ln = data[i]
        if ln == 0:
            # advance to next sector boundary
            i = ((i // 2048) + 1) * 2048
            continue
        rec = data[i:i+ln]
        ext_len = rec[1]
        lba = struct.unpack_from('<I', rec, 2)[0]
        size = struct.unpack_from('<I', rec, 10)[0]
        flags = rec[25]
        name_len = rec[32]
        name = rec[33:33+name_len]
        if name_len == 1 and name in (b'\x00', b'\x01'):
            pass
        else:
            entries.append((lba, size, flags, name.decode('ascii', 'replace')))
        i += ln
    return entries

def list_rec(f, lba, size, depth, maxdepth, prefix=""):
    entries = read_dir(f, lba, size)
    for (lba2, size2, flags, name) in entries:
        if name in ('.', '..'):
            continue
        isdir = bool(flags & 2)
        print(f"{prefix}{name}{'/' if isdir else ''}  ({size2} bytes, lba {lba2})")
        if isdir and depth < maxdepth:
            list_rec(f, lba2, size2, depth+1, maxdepth, prefix + "  ")

path = sys.argv[1]
with open(path, 'rb') as f:
    f.seek(16*2048)
    pvd = f.read(2048)
    print("PVD:", pvd[1:6], "sysid:", pvd[8:40])
    root = pvd[156:156+34]
    lba = struct.unpack_from('<I', root, 2)[0]
    size = struct.unpack_from('<I', root, 10)[0]
    list_rec(f, lba, size, 0, 2)
