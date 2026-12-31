# make-init-boot.py INIT_BOOT PILIH JAGA BUSYBOX APPLETS LPMAP PMOS_INIT OUT [WAIT_SECONDS [GUARD_SECONDS]] : add the dual boot to an init_boot
# INIT_BOOT is the owner's own, rooted or not; it is not in this repository. Nothing in it is changed: its /init moves to
# /init.ksu (rooted) or /init.real (not rooted), pilih becomes /init, and /pmos is added. Needs the python module lz4.
import sys, struct, hashlib, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'boot-image'))
from bootimg import *
src, pilih, jaga, bb, applets, lpmap, pinit, out = sys.argv[1:9]; wait = sys.argv[9] if len(sys.argv) > 9 else '180'; guard = sys.argv[10] if len(sys.argv) > 10 else '300'
b = rd(src); n, = struct.unpack_from('<I', b, 12); P = lambda x: (x + 4095) // 4096 * 4096
old = cpio(dec(b[4096:4096 + n])[0]); names = [e[0] for e in old]
assert 'init' in names and 'pmos' not in names and 'init.ksu' not in names, 'not a plain or rooted init_boot, or done already'
rooted = 'init.real' in names; moved = 'init.ksu' if rooted else 'init.real'
proto = next(e[1] for e in old if e[0] == 'init')
V = lambda mode: [0, mode, 0, 0, 1, proto[5], 0, 0, 0, 0, 0, 0, 0]
es = []
for e in old:
    if e[0] == 'init':
        es.append(['init', list(e[1]), rd(pilih)]); es.append([moved, list(e[1]), e[2]])
    else:
        es.append(e)
es += [['pmos', V(0o40755), b''], ['pmos/bin', V(0o40755), b''], ['pmos/busybox', V(0o100755), rd(bb)], ['pmos/lpmap', V(0o100755), rd(lpmap)], ['pmos/kone-jaga', V(0o100755), rd(jaga)], ['pmos/jaga', V(0o100644), guard.encode() + b'\n'],
       ['pmos/init', V(0o100755), rd(pinit)], ['pmos/tunggu', V(0o100644), wait.encode() + b'\n']]
es += [['pmos/bin/' + a, V(0o120777), b'../busybox'] for a in open(applets).read().split() if a != 'busybox']
c = enc(mk(es)); h = bytearray(b[:4096]); struct.pack_into('<I', h, 12, len(c))
z, fixed = avb(bytes(h) + c.ljust(P(len(c)), b'\0'), b); open(out, 'wb').write(z)
# read it back: every old file is still there, byte for byte, under its old or its new name
y = rd(out); m, = struct.unpack_from('<I', y, 12); new = {e[0]: e for e in cpio(dec(y[4096:4096 + m])[0])}
for e in old:
    k = moved if e[0] == 'init' else e[0]; assert new[k][2] == e[2] and new[k][1][1:4] == e[1][1:4], e[0]
assert new['init'][2] == rd(pilih) and [i for i in range(4096) if y[i] != b[i] and not 12 <= i < 16] == [] and len(y) == len(b)
print('rooted' if rooted else 'not rooted', '| old /init is now /' + moved, '| ramdisk', n, '->', len(c), 'of', len(b) - 4096, '| entries', len(old), '->', len(new),
      '| hash updated', bool(fixed), '| sha256', hashlib.sha256(y).hexdigest())
