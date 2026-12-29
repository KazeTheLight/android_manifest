#!/bin/bash
# Trial build of the klee tree against Linux 7.4: keep going after errors and report them all.
TOP=$PWD; HERE=$(cd "$(dirname "$0")" && pwd); L=$TOP/out-7.3/log; S=$TOP/ringkas.txt
case $1 in
patch) cd kernel-7.3; for p in "$HERE"/patch/*.patch; do n=$(basename $p); t=$(grep -m1 '^Subject' $p | cut -c10-90)
    if patch -p1 -R --dry-run -f -s < $p >/dev/null 2>&1; then r="already there"; elif patch -p1 --dry-run -f -s < $p >/dev/null 2>&1; then patch -p1 -f -s --no-backup-if-mismatch < $p; r=applied; else r=FAILED; patch -p1 --dry-run -f < $p | grep -E "FAILED|can't" | head -4; fi
    echo "patch $r: $n $t" | tee -a $S; done ;;
siap) sed -e 's/-j"\$JOBS"/-k -j"$JOBS"/' -e 's/^set -e$//' -e 's/|| fail "\([^"]*\)"/|| { echo "GAGAL \1"; echo "GAGAL \1" >> "$TOP\/gagal.txt"; }/' .repo-7.3/7.3/build.sh > .repo-7.3/7.3/coba.sh; sed -i 's/GIT_DIR=\/nonexistent EXTRA_SYMBOLS/KBUILD_MODPOST_WARN=1 GIT_DIR=\/nonexistent EXTRA_SYMBOLS/' .repo-7.3/7.3/coba.sh; chmod +x .repo-7.3/7.3/coba.sh; grep -nE "GAGAL|-k -j|MODPOST_WARN" .repo-7.3/7.3/coba.sh | cut -c1-150 ;;
hitung) python3 - "$L" <<'P' | tee -a $S
import re,sys,glob,os,collections
tot=collections.Counter()
for f in sorted(glob.glob(sys.argv[1]+'/*.log')):
    t=open(f,errors='replace').read(); E=collections.OrderedDict()
    for m in re.finditer(r'^(\S+?):(\d+):\d+: (?:fatal )?error: (.*)$',t,re.M): E.setdefault((os.path.normpath(m[1]),m[2],m[3]),1)
    U=sorted(set(re.findall(r'(?:ERROR|WARNING): modpost: "(\w+)" \[([^\]]+)\] undefined',t))); o=sorted(set(re.findall(r'^make\S*: \*\*\* \[[^\]]*?: (\S+\.o)\]',t,re.M)))
    if not(E or U or o): print('OK   ',os.path.basename(f)); continue
    print('RUSAK',os.path.basename(f),'| objek gagal',len(o),'| error',len(E),'| simbol hilang',len({u[0] for u in U}))
    c=collections.Counter(re.sub(r"'[^']{60,}'","'..'",k[2])[:120] for k in E)
    for k,v in c.most_common(45): print('   %3d %s'%(v,k)); tot[k]+=v
    for x in o[:80]: print('     o',x)
    if U: print('     simbol:',' '.join(sorted({u[0] for u in U}))[:1500])
P
;;
esac
