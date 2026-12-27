# overlay.py DIST BAZEL_BIN TARGETS... : put the rebuilt modules that really differ into the files of the base build
import sys, os, subprocess as S, hashlib, shutil, tempfile
dist, binroot, targets = sys.argv[1], sys.argv[2], sys.argv[3:]
T = tempfile.mkdtemp()
def norm(f):
    o = T + '/x'; S.run(['llvm-objcopy', '--strip-debug', '--remove-section=.note.gnu.build-id', f, o], check=True)
    return hashlib.sha256(open(o, 'rb').read()).hexdigest()
def info(f, k): return S.run(['modinfo', '-F', k, f], check=True, capture_output=True, text=True).stdout.strip()
new = {}
for t in targets:
    pkg, name = t[2:].split(':'); k = 0
    for d, r, fs in [(f'{x}/{pkg}', r, fs) for x in binroot.split(':') for r, _, fs in os.walk(f'{x}/{pkg}')]:
        if not os.path.relpath(r, d).split('/')[0].startswith(name + '.'): continue
        for f in fs:
            if f.endswith('.ko') and 'unstripped' not in r: new.setdefault(f, os.path.join(r, f)); k += 1
    print(t, 'modules', k); assert k, 'no modules built for ' + t
old = {}
for r, _, fs in os.walk(dist):
    for f in fs:
        # Only the installed copy comes from these targets. The kernel builds put their own
        # variant of some modules (zsmalloc, mtk-socinfo, ...) elsewhere, those must stay.
        if f.endswith('.ko') and '_modules_install.' in r: old.setdefault(f, []).append(os.path.join(r, f))
miss = sorted(set(new) - set(old)); print('not in the base build', len(miss), miss[:20])
same = 0; ch = []
for f in sorted(set(new) & set(old)):
    h = norm(new[f]); diff = [o for o in old[f] if norm(o) != h]
    if not diff: same += 1; continue
    assert info(new[f], 'vermagic') == info(diff[0], 'vermagic'), f
    for o in diff: os.chmod(o, 0o644); shutil.copyfile(new[f], o)
    ch.append(f); print('REPLACED', f, len(diff), 'copies')
print('same', same, 'replaced', len(ch)); assert ch, 'nothing changed, the base build already has this code'
open(os.path.join(dist, 'fast-replaced.txt'), 'w').write('\n'.join(ch) + '\n')
