# mklp.py OUT SIZE_MIB NAME:SIZE_MIB[:FILE]... : a small "super" with Android's logical partition metadata, for the tests.
# Names that end in _a go into the group of the ROM, the others into "default", as fastbootd does for a new partition.
# Prints "NAME OFFSET BYTES" for each partition.
import sys, struct, hashlib
out, size = sys.argv[1], int(sys.argv[2]) << 20
MAX, SLOTS, ALIGN = 65536, 3, 2048
sha = lambda b: hashlib.sha256(b).digest()
geo = struct.pack('<II32sIII', 0x616c4467, 52, b'', MAX, SLOTS, 4096)
geo = geo[:8] + sha(geo) + geo[40:]
parts = b''; exts = b''; at = ALIGN; put = []
for i, a in enumerate(sys.argv[3:]):
    nm, mib, *f = a.split(':'); n = int(mib) << 11
    parts += struct.pack('<36sIIII', nm.encode(), 1 if nm.endswith('_a') else 0, i, 1, 1 if nm.endswith('_a') else 0)
    exts += struct.pack('<QIQI', n, 0, at, 0)
    put.append((nm, at * 512, n * 512, f[0] if f else None)); at += (n + ALIGN - 1) // ALIGN * ALIGN
assert at * 512 <= size, 'does not fit'
groups = struct.pack('<36sIQ', b'default', 0, 0) + struct.pack('<36sIQ', b'main_a', 0, size * 3 // 4)
devs = struct.pack('<QIIQ36sI', ALIGN, 1 << 20, 0, size, b'super', 0)
tables = parts + exts + groups + devs
desc = b''; off = 0
for t, e in ((parts, 52), (exts, 24), (groups, 48), (devs, 64)):
    desc += struct.pack('<III', off, len(t) // e, e); off += len(t)
head = lambda s: struct.pack('<IHHI32sI32s', 0x414c5030, 10, 2, 256, s, len(tables), sha(tables)) + desc + struct.pack('<I124s', 1, b'')
meta = head(sha(head(b''))) + tables
assert len(head(b'')) == 256 and len(meta) <= MAX
with open(out, 'wb') as o:
    o.truncate(size)
    for k in (1, 2):
        o.seek(4096 * k); o.write(geo)
    for k in range(2 * SLOTS):
        o.seek(4096 * 3 + MAX * k); o.write(meta)
    for nm, start, n, f in put:
        if f:
            d = open(f, 'rb').read(); assert len(d) <= n, nm + ' is larger than its partition'
            o.seek(start); o.write(d)
        print(nm, start, n)
