import subprocess,sys,os,re,shutil,time
root,mode=sys.argv[1],sys.argv[2]; T0=time.time()
img=[os.path.join(d,'Image') for d,_,f in os.walk(root) if 'Image' in f][0]; print('Image',img,flush=True)
L=[l.split() for l in open('mods.txt')]
if mode in('control','c66'): L=L[:2]
W='rd'; shutil.rmtree(W,ignore_errors=True)
for d in ('bin','dev','proc','sys','tmp','lib'): os.makedirs(f'{W}/{d}')
shutil.copy('/opt/kt/busybox',W+'/bin/busybox'); [os.symlink('/bin/busybox',f'{W}/bin/{x}') for x in open('/opt/kt/applets').read().split() if x!='busybox']
shutil.copy('test',W+'/test'); shutil.copy('init',W+'/init'); os.chmod(W+'/init',0o755)
K=subprocess.run(['modinfo','-F','vermagic',os.path.join(root,L[0][1])],capture_output=True,text=True).stdout.split()[0]; M=f'{W}/lib/modules/{K}'; os.makedirs(M)
for n,p in L:
    s=os.path.join(root,p)
    if not os.path.exists(s): print('tidak ada',p); continue
    subprocess.run(['strip','--strip-debug','-o',f'{M}/{n}.ko',s],check=True)
r=subprocess.run(['depmod','-b',W,'-e','-F',os.environ.get('SYSMAP') or '/dev/null',K] if os.environ.get('SYSMAP') else ['depmod','-b',W,K],capture_output=True,text=True); print('depmod',r.returncode,r.stderr[:1500])
skip=set(); full=mode=='modules'; names=[n for n,_ in L]
dep={}
for l in open(M+'/modules.dep'):
    k,v=l.split(':'); dep[k[:-3]]={x[:-3] for x in v.split()}
BAD=r'CFI failure|Unable to handle|Internal error|Kernel panic|kernel BUG|disagrees about|Unknown symbol|invalid module format|panicked|soft lockup|rcu.*stall'
def boot(log):
    subprocess.run(f"cd {W} && find . | cpio -o -H newc --quiet | gzip -1 > ../rd.gz",shell=True,check=True)
    with open(log,'wb') as f:
        q=subprocess.Popen(['qemu-system-aarch64','-M','virt,gic-version=3','-cpu','max,pauth-impdef=on','-accel','tcg,thread=multi','-smp','4','-m','4096','-nographic','-no-reboot','-kernel',img,'-initrd','rd.gz','-append','sched_proxy_exec=0 console=ttyAMA0 earlycon loglevel=7 panic=-1 printk.devkmsg=on'],stdin=subprocess.DEVNULL,stdout=f,stderr=f)
        sz=-1; last=time.time(); t0=last
        while q.poll() is None:
            time.sleep(1); n=os.path.getsize(log)
            if n!=sz: sz,last=n,time.time()
            if time.time()-last>60 or time.time()-t0>900: q.kill(); q.wait(); return 'MACET'
        return q.returncode
skip={'log_store','aee_hangdet','scp','cpufreq_sugov_ext','mtk_lpm_dbg_common_v2'} if full else skip
skip|={n for n in names if dep.get(n,set())&skip}; print('awal dilewati',len(skip),sorted(skip))
for k in range(5 if full else 1):
    if full:
        open(W+'/order','w').write(''.join(n+'\n' for n in names if n not in skip))
        if False: pass
        elif os.path.exists(W+'/tolerant'): os.remove(W+'/tolerant')
    log=f'log-{mode}-{k}.txt'; rc=boot(log); t=open(log,errors='replace').read()
    seg=re.split(r'@@LOAD (\S+)',t); ld=seg[1::2]; cul={}
    for n,x in zip(ld,seg[2::2]):
        e=re.findall(r'[^\r\n]*(?:'+BAD+r')[^\r\n]*',x)
        if e or '@@HANG' in x: cul[n]=(e+re.findall(r'pc : [^\r\n]*',x)+re.findall(r'@@HANG[^\r\n]*',x))[:4]
    end='@@END' in t
    print(f'== putaran {k} rc={rc} detik={int(time.time()-T0)} dicoba={len(ld)} selesai={end}',flush=True)
    if not end and ld and ld[-1] not in cul: cul[ld[-1]]=['terakhir sebelum berhenti']
    for n,e in cul.items(): print('  BERMASALAH',n); [print('      ',x[:190]) for x in e]
    for x in re.findall(r'@@(?!LOAD |HANG)[^\r\n]*',t)[:90]: print('  '+x[:200])
    if not ld and not end: print(t[-2500:])
    if not full or (end and not cul): break
    skip|=set(cul); skip|={n for n in names if dep.get(n,set())&skip}; print('  dilewati berikutnya',len(skip),sorted(skip),flush=True)
print('dilewati:',sorted(skip)); t=open(log,errors='replace').read()
ok='@@END' in t and '@@BINDERFS PASS' in t and '@@ZRAM PASS' in t
ash='@@ASHMEM PASS' in t
if mode=='control': print('KONTROL: ashmem',ash,'(harus False)'); sys.exit(0 if '@@BOOT' in t and not ash else 1)
if mode=='c66': print('C66 ashmem',ash); sys.exit(0 if ash else 1)
print('HASIL',mode,'boot/binder/zram',ok,'ashmem',ash); sys.exit(0 if ok and ash else 1)
