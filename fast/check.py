# check.py BASE_SOURCES NEW_SOURCES TARGETS... : may this change be built module-only on top of the base build?
import sys, re, json, subprocess, urllib.request
import xml.etree.ElementTree as X
def load(f): return {p.get('path') or p.get('name'): (p.get('name'), p.get('revision')) for p in X.parse(f).getroot().iter('project')}
a, b = load(sys.argv[1]), load(sys.argv[2]); targets = sys.argv[3:]
OK = {'kernel_device_modules-6.18', 'vendor/mediatek/kernel_modules'}
bad = [f'{p}: {a.get(p)} -> {b.get(p)}' for p in sorted(set(a) | set(b)) if a.get(p) != b.get(p) and p not in OK]
if bad: sys.exit('needs a full build, other projects changed:\n' + '\n'.join(bad))
err = []; n = 0
for p in sorted(OK):
    if a[p] == b[p]: continue
    r = json.loads(subprocess.run(['gh', 'api', f'repos/KazeTheLight/{a[p][0]}/compare/{a[p][1]}...{b[p][1]}'], check=True, capture_output=True, text=True).stdout)
    if r['status'] != 'ahead' or len(r['files']) >= 300: sys.exit(f"needs a full build, {p}: {r['status']}, {len(r['files'])} files")
    for f in r['files']:
        f = f['filename']; n += 1; full = f'{p}/{f}'; print('changed', full)
        if f == 'kernel/kleaf/mgk_64.bzl':
            # Module list only. Its contents reach every Bazel action, so build with the list of the base.
            u = f'https://raw.githubusercontent.com/KazeTheLight/{a[p][0]}/{a[p][1]}/{f}'
            open(full, 'wb').write(urllib.request.urlopen(u, timeout=60).read()); print('  using the version of the base build'); continue
        if not f.endswith(('.c', '.S')): err.append(f'{full}: only .c and .S files are safe in module-only mode')
        elif p.startswith('kernel_device') and not any(t.endswith(':mgk_64_k66_modules') for t in targets): err.append(f'{full}: no target covers it')
        elif p.startswith('vendor') and not any(full.startswith(t[2:].split(':')[0] + '/') for t in targets): err.append(f'{full}: no target covers it')
if err: sys.exit('needs a full build or other targets:\n' + '\n'.join(err))
print('module-only build is safe,', n, 'files changed')
