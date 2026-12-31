# cek.py DIR : judge the runs of test.sh from their logs and from the checksums of the disk before and after.
import sys, re, os
W = sys.argv[1]; bad = 0
EV = re.compile(r'(@@[A-Z]+[^\r\n]*|kone-pilih: [^\r\n]*|kone-pmos: [^\r\n]*|K-HANG [^\r\n]*)')
CRASH = re.compile(r'[^\r\n]*(?:Unable to handle|Internal error|Kernel panic|kernel BUG|CFI failure|Attempted to kill init)[^\r\n]*')
A0, A1, END = r'@@ANDROID 0 BERSIH pmsg=ada', r'@@ANDROID 1 BERSIH pmsg=ada', r'@@SELESAI'
ASK, IN, HOME = r'kone-pilih: the other system was asked', r'kone-pmos: masuk ke rootfs', r'kone-pmos: restart, kembali ke Android'
# name: (what it shows, events that must come in this order, events that must not come, parts of the disk that may change)
RUNS = {
    'biasa':  ('no request: Android twice', [A0, A1, END], [r'kone-pmos', ASK], set()),
    'baik':   ('request: the other system once, then Android', [A0, ASK, IN, r'@@PMOS rootfs pid=1 akar=\S*kone_pmos / ext4 rw', r'@@PMOS tulis 1', A1, END], [r'TERPASANG', r'DARURAT'], {'pmos'}),
    'tanpa':  ('request, but no partition pmos: back to Android', [A0, ASK, r'kone-pmos: DARURAT: tidak ada partisi pmos', HOME, A1, END], [r'@@PMOS'], set()),
    'kosong': ('request, but pmos is empty: back to Android', [A0, ASK, r'kone-pmos: DARURAT: partisi pmos tidak berisi', HOME, A1, END], [r'@@PMOS'], set()),
    'lama':   ('request that is not the last thing written: Android', [A0, A1, END], [r'kone-pmos', ASK], set()),
    'modul':  ('request, with the modules of the phone', [A0, ASK, r'kone-pmos: modul: \d+ dimuat, 0 gagal', r'K-HANG tidak aktif', IN, r'@@PMOS rootfs', r'@@PMOS tulis 1', A1, END], [r'TERPASANG', r'DARURAT', r'K-HANG restart'], {'pmos'}),
}
for n, (what, want, never, may) in RUNS.items():
    f = f'{W}/log-{n}.txt'
    if not os.path.exists(f):
        print(f'SKIP {n}'); continue
    t = open(f, errors='replace').read(); ev = EV.findall(t); p = 0; err = []
    for w in want:
        k = next((i for i in range(p, len(ev)) if re.search(w, ev[i])), None)
        if k is None: err.append('missing, or out of order: ' + w); break
        p = k + 1
    err += ['must not happen: ' + x for x in never if re.search(x, t)]
    if len(re.findall(ASK, t)) > 1: err.append('the request was honoured more than once')
    if 'KOTOR' in t: err.append('something was left behind for Android')
    err += ['crash: ' + x.strip()[:150] for x in CRASH.findall(t)[:3]]
    a = dict(x.split('=') for x in open(f'{W}/awal-{n}.txt').read().split()); b = dict(x.split('=') for x in open(f'{W}/akhir-{n}.txt').read().split())
    ch = {k for k in a if a[k] != b[k]}
    if ch - may: err.append('changed on the disk: ' + ' '.join(sorted(ch - may)))
    if may - ch: err.append('expected a write to: ' + ' '.join(sorted(may - ch)))
    print(('FAIL' if err else 'PASS'), n + ':', what, '| disk changed:', ' '.join(sorted(ch)) or 'nothing')
    for e in err: print('     ', e)
    for e in ev:
        if err or re.search(r'modul:|K-HANG (?!P |R |S |C )', e): print('      >', e[:170])
    if err: print(t[-1500:]); bad = 1
sys.exit(bad)
