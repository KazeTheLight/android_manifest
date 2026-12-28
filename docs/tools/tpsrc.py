import os,re,sys,glob,struct
sys.path.insert(0,os.path.expanduser('~/klee')); from tpcek import E,iters,T
H=os.path.expanduser; R=H('~/klee/src/'); pairs={}
for top in ('kernel_device_modules-6.18/drivers','kernel_device_modules-6.18/sound','vendor/mediatek/kernel_modules'):
    for d,_,fs in os.walk(R+top):
        if re.search(r'mali_(bifrost|valhall)|mali-r4[0-8]',d): continue
        for f in fs:
            if not f.endswith(('.c','.h')) or not os.path.exists(os.path.join(d,f)): continue
            p=os.path.join(d,f); t=open(p,errors='replace').read()
            for a,b in re.findall(r'\.name\s*=\s*"(\w+)"\s*,\s*\.func\s*=\s*\(?(?:void \*\)?)?\s*&?(\w+)',t): pairs.setdefault((a,b),set()).add(p[len(R):])
            for a,b in re.findall(r'(?:met_tracepoint_probe_reg|probe_reg\w*)\(\s*"(\w+)"\s*,\s*(?:\(void ?\*\))?\s*(\w+)',t): pairs.setdefault((a,b),set()).add(p[len(R):])
            for a,b in re.findall(r'strcmp\([^;]*"(\w+)"[^;]*;?[^}]*?tracepoint_probe_register\(\w+,\s*(\w+)',t): pairs.setdefault((a,b),set()).add(p[len(R):])
for a,b in (('sched_process_exit','process_exit_callback'),('sys_enter','tracepoint_callback_func'),('selinux_audited','probe_selinux_audited')): pairs.setdefault((a,b),set()).add('(langsung)')
def funcs(p):
    e=E(p); want={b for _,b in pairs}; r=[]
    for nm,ty,sh,v,z in e.sy:
        k=nm.split('.')[0]
        if ty==2 and 0<sh<len(e.h) and k in want:
            q=e.d(sh); r.append((k,struct.unpack_from('<I',q,v-4)[0] if v>=4 else None))
    return os.path.basename(p),r
if __name__=='__main__':
    vm=glob.glob(H('~/klee/t/art/src/out/dist/**/vmlinux'),recursive=True)[0]; kos={}
    for r in ('~/klee/t/pack/w/vendor_dlkm','~/klee/t/pack/w/system_dlkm','~/klee/t/pack/out/vb'):
        for p in glob.glob(H(r)+'/**/*.ko',recursive=True): kos.setdefault(os.path.basename(p),p)
    with T(8) as x:
        X=x.submit(iters,vm,True); it={}
        for r in x.map(iters,kos.values(),chunksize=8): it.update(r)
        it.update(X.result()); F={}
        for m,r in x.map(funcs,kos.values(),chunksize=8):
            for k,h in r: F.setdefault(k,[]).append((m,h))
    ok=0; miss=[]
    for (a,b),src in sorted(pairs.items()):
        if b not in F: continue
        for m,h in F[b]:
            if a not in it: miss.append((m,a,b)); continue
            if it[a]==h: ok+=1
            else: print('BEDA',m,a,b,hex(h or 0),hex(it[a]),sorted(src)[0])
    print('pasangan di HP yang cocok',ok); print('tracepoint tidak ada di 6.18:',miss)
