import subprocess,sys,os,re,shutil,time
root,mode=sys.argv[1],sys.argv[2]; T0=time.time()
img=[os.path.join(d,'Image') for d,_,f in os.walk(root) if 'Image' in f][0]; print('Image',img,flush=True)
L=[l.split() for l in open('mods.txt')]
if mode in('control','c66'): L=L[:2]
W='rd'; shutil.rmtree(W,ignore_errors=True)
for d in ('bin','dev','proc','sys','tmp','lib'): os.makedirs(f'{W}/{d}')
shutil.copy('/bin/busybox',W+'/bin/busybox'); subprocess.run(['chroot',W,'/bin/busybox','--install','-s','/bin'],check=True)
shutil.copy('test',W+'/test'); shutil.copy('init',W+'/init'); os.chmod(W+'/init',0o755)
K='6.18.65-rethinking'; M=f'{W}/lib/modules/{K}'; os.makedirs(M)
for n,p in L:
    s=os.path.join(root,p)
    if not os.path.exists(s): print('tidak ada',p); continue
    subprocess.run(['strip','--strip-debug','-o',f'{M}/{n}.ko',s],check=True)
r=subprocess.run(['depmod','-b',W,'-e','-F',os.environ.get('SYSMAP') or '/dev/null',K] if os.environ.get('SYSMAP') else ['depmod','-b',W,K],capture_output=True,text=True); print('depmod',r.returncode,r.stderr[:1500])
skip=[]; full=mode=='modules'; best=''
for k in range(25 if full else 1):
    if full: open(W+'/order','w').write(''.join(n+'\n' for n,_ in L if n not in skip))
    subprocess.run(f"cd {W} && find . | cpio -o -H newc --quiet | gzip -1 > ../rd.gz",shell=True,check=True)
    log=f'log-{mode}-{k}.txt'
    with open(log,'wb') as f:
        try: rc=subprocess.run(['qemu-system-aarch64','-M','virt,gic-version=3','-cpu','max,pauth-impdef=on','-accel','tcg,thread=multi','-smp','4','-m','4096','-nographic','-no-reboot','-kernel',img,'-initrd','rd.gz','-append','console=ttyAMA0 earlycon loglevel=7 panic=-1 printk.devkmsg=on'],stdin=subprocess.DEVNULL,stdout=f,stderr=f,timeout=400).returncode
        except subprocess.TimeoutExpired: rc='TIMEOUT'
    t=open(log,errors='replace').read(); mk=re.findall(r'@@(?!LOAD )[^\r\n]*',t); ld=re.findall(r'@@LOAD (\S+)',t); print(*re.findall(r'ASHMEM [^\r\n]*',t),sep='\n') if not full else 0
    print(f'== putaran {k} rc={rc} detik={int(time.time()-T0)} dimuat={len(ld)}',flush=True)
    for e in re.findall(r'[^\r\n]*(?:CFI failure|Unable to handle|Internal error|Kernel panic|disagrees about|Unknown symbol|invalid module format|WARNING:|BUG:|rust_kernel: panicked|pc : )[^\r\n]*',t)[:25]: print('   ',e[:200])
    end='@@END' in t
    if end or not full or not ld:
        for m in mk[:80]: print('  @@'+m)
        if not mk: print(t[-3000:])
        break
    print('   PENYEBAB:',ld[-1],flush=True); skip.append(ld[-1])
    if time.time()-T0>2400: print('waktu habis'); break
print('dilewati:',skip); t=open(log,errors='replace').read()
ok='@@END' in t and '@@BINDERFS PASS' in t and '@@ZRAM PASS' in t
ash='@@ASHMEM PASS' in t
if mode=='control': print('KONTROL: ashmem',ash,'(harus False)'); sys.exit(0 if '@@BOOT' in t and not ash else 1)
if mode=='c66': print('C66 ashmem',ash); sys.exit(0 if ash else 1)
print('HASIL',mode,'boot/binder/zram',ok,'ashmem',ash); sys.exit(0 if ok and ash else 1)
