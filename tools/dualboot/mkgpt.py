# mkgpt.py DISK BLOCK NAME:START_MIB:SIZE_MIB... : write a GPT for blocks of BLOCK bytes into the image DISK.
# UFS has blocks of 4096 bytes and the kernel looks for the table in those; sfdisk of Ubuntu 24.04 only writes 512.
import sys, struct, zlib, uuid, os
disk, bs = sys.argv[1], int(sys.argv[2]); last = os.path.getsize(disk) // bs - 1; nent = 128; eb = nent * 128 // bs
LINUX = uuid.UUID('0FC63DAF-8483-4772-8E79-3D69D8477DE4').bytes_le; ent = b''
for i, a in enumerate(sys.argv[3:]):
    nm, st, sz = a.split(':'); s = int(st) * (1 << 20) // bs; n = int(sz) * (1 << 20) // bs
    assert s >= 2 + eb and s + n - 1 <= last - eb - 1, nm + ' does not fit'
    ent += LINUX + uuid.uuid5(uuid.NAMESPACE_DNS, nm).bytes_le + struct.pack('<QQQ', s, s + n - 1, 0) + nm.encode('utf-16le').ljust(72, b'\0')
ent = ent.ljust(nent * 128, b'\0')
def head(me, other, entries):
    h = lambda c: struct.pack('<8sIIIIQQQQ16sQIII', b'EFI PART', 0x10000, 92, c, 0, me, other, 2 + eb, last - eb - 1, uuid.uuid5(uuid.NAMESPACE_DNS, 'kone-test').bytes_le, entries, nent, 128, zlib.crc32(ent))
    return h(zlib.crc32(h(0))).ljust(bs, b'\0')
with open(disk, 'r+b') as f:
    f.write((b'\0' * 446 + struct.pack('<BBBBBBBBII', 0, 0, 2, 0, 0xee, 0xff, 0xff, 0xff, 1, min(last, 0xffffffff)) + b'\0' * 48 + b'\x55\xaa').ljust(bs, b'\0'))
    f.seek(bs); f.write(head(1, last, 2)); f.write(ent)
    f.seek((last - eb) * bs); f.write(ent); f.write(head(last, 1, last - eb))
