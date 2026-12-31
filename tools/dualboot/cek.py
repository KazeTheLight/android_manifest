# cek.py DIR : judge the runs of test.sh from their logs and from the checksums of the disk before and after.
import sys, re, os
W = sys.argv[1]; bad = 0
EV = re.compile(r'(@@[A-Z]+[^\r\n]*|kone-pilih: [^\r\n]*|kone-pmos: [^\r\n]*|kone-jaga: [^\r\n]*|K-HANG [^\r\n]*)')
CRASH = re.compile(r'[^\r\n]*(?:Unable to handle|Internal error|Kernel panic|kernel BUG|CFI failure|Attempted to kill init|EXT4-fs error|I/O error)[^\r\n]*')
A0, A1, END = r'@@ANDROID 0 BERSIH', r'@@ANDROID 1 BERSIH', r'@@SELESAI'
ASK, IN, HOME = r'kone-pilih: the other system was asked', r'kone-pmos: masuk ke rootfs', r'kone-pmos: restart, kembali ke Android'
UP, DEAD = r'kone-jaga: sistem melapor hidup', r'kone-jaga: tidak ada tanda hidup'
LOCK = r'kone-pmos: kunci: \d+ disk dan partisi hanya-baca, termasuk: nvram nvdata protect1 userdata super'
SHUT, FREE = r'@@PMOS terkunci [1-9]\d* pid_max=32768', r'@@ANDROID bisa-menulis'
# name: (what it shows, events that must come in this order, events that must not come, parts of the disk that must change)
# "pmos" may always change once it was mounted: mounting writes to it.
# The guard's line and the line of the system that reports to it come from two processes: only one of them is in the order.
RUNS = {
    'biasa':  ('no request: Android twice', [A0, A1, FREE, END], [r'kone-pmos', ASK], set()),
    'baik':   ('request: the other system once, then Android', [A0, ASK, r'kone-jaga: menjaga, batas 45', LOCK, IN, r'@@PMOS rootfs pid=1 akar=\S*kone_pmos / ext4 rw', r'@@PMOS tulis 1', UP, SHUT, A1, FREE, END], [r'TERPASANG', r'DARURAT', DEAD, r'TEMBUS'], {'pmos'}),
    'macet':  ('request, but the other system hangs: the guard restarts to Android', [A0, ASK, LOCK, IN, r'@@PMOS macet', DEAD, A1, FREE, END], [r'DARURAT', UP], set()),
    'tanpa':  ('request, but no partition pmos: back to Android', [A0, ASK, LOCK, r'kone-pmos: DARURAT: tidak ada partisi pmos', HOME, A1, FREE, END], [r'@@PMOS'], set()),
    'kosong': ('request, but pmos is empty: back to Android', [A0, ASK, LOCK, r'kone-pmos: DARURAT: partisi pmos tidak berisi', HOME, A1, FREE, END], [r'@@PMOS'], set()),
    'lama':   ('the words of a request earlier in the log, then a plain restart: Android', [A0, A1, FREE, END], [r'kone-pmos', ASK], set()),
    'modul':  ('request, with the modules of the phone', [A0, ASK, r'kone-pmos: modul: \d+ dimuat, 0 gagal', LOCK, IN, r'@@PMOS rootfs', r'@@PMOS tulis 1', UP, SHUT, A1, FREE, END], [r'TERPASANG', r'DARURAT', r'K-HANG restart', DEAD, r'TEMBUS'], {'pmos'}),
    'asli':   ('request, with the real root file system', [A0, ASK, LOCK, IN, r'@@PMOS asli hidup sshd=[1-9]\d* pid_max=32768 os=alpine', A1, FREE, END], [r'DARURAT', DEAD], set()),
}
for n, (what, want, never, must) in RUNS.items():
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
    if n == 'asli' and not re.search(UP, t): err.append('the root file system did not report to the guard')
    if n == 'modul' and 'K-HANG tidak aktif' not in t: err.append('the hang recorder did not stand down')
    err += ['crash: ' + x.strip()[:150] for x in CRASH.findall(t)[:3]]
    a = dict(x.split('=') for x in open(f'{W}/awal-{n}.txt').read().split()); b = dict(x.split('=') for x in open(f'{W}/akhir-{n}.txt').read().split())
    ch = {k for k in a if a[k] != b[k]}
    may = {'pmos'} if re.search(IN, t) else set()
    if ch - may - must: err.append('changed on the disk: ' + ' '.join(sorted(ch - may - must)))
    if must - ch: err.append('expected a write to: ' + ' '.join(sorted(must - ch)))
    print(('FAIL' if err else 'PASS'), n + ':', what, '| disk changed:', ' '.join(sorted(ch)) or 'nothing')
    for e in err: print('     ', e)
    for e in ev:
        if err or re.search(r'modul:|asli|K-HANG (?!P |R |S |C )', e): print('      >', e[:170])
    if err: print(t[-1500:]); bad = 1
sys.exit(bad)
