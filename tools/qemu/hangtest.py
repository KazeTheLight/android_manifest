# hangtest.py ART MODE(hang|recovery|fastbootd) : does the hang recorder fire, draw and restart, and stay quiet in recovery?
import subprocess,sys,os,shutil,struct,time,re
KILL=('hang','panic','oops','lock','konsol')
root,mode=sys.argv[1:3]; W='rd'; img=[os.path.join(d,'Image') for d,_,f in os.walk(root) if 'Image' in f][0]
L=[l.split() for l in open('mods.txt')]; shutil.rmtree(W,ignore_errors=True)
for d in ('bin','dev','proc','sys','tmp'): os.makedirs(f'{W}/{d}')
shutil.copy('/opt/kt/busybox',W+'/bin/busybox'); [os.symlink('/bin/busybox',f'{W}/bin/{x}') for x in open('/opt/kt/applets').read().split() if x!='busybox']
K=subprocess.run(['modinfo','-F','vermagic',os.path.join(root,L[0][1])],capture_output=True,text=True).stdout.split()[0]; M=f'{W}/lib/modules/{K}'; os.makedirs(M)
for n,p in L:
    s=os.path.join(root,p)
    if os.path.exists(s): subprocess.run(['strip','--strip-debug','-o',f'{M}/{n}.ko',s],check=True)
subprocess.run(['depmod','-b',W,K],check=True)
shutil.copy('/opt/kt/busybox',f'{W}/bin/{mode}') if mode not in KILL else None
fake='' if mode in KILL else f'cp /bin/busybox /tmp/{mode}; (exec -a sleep /tmp/{mode} 400) &\n'
open(W+'/init','w').write('#!/bin/sh\nexport PATH=/bin\nmount -t devtmpfs d /dev 2>/dev/null || { mount -t tmpfs d /dev; mknod /dev/console c 5 1; mknod /dev/null c 1 3; }; mount -t proc p /proc; mount -t sysfs s /sys; mount -t tmpfs t /tmp\nexec >/dev/console 2>&1\n'+fake+'cat /proc/*/comm | sort | uniq | grep -E "recovery|fastbootd"\nmodprobe tinysys-scmi 2>/dev/null || modprobe tinysys_scmi; echo "@@MOD $?"\ngrep scmi /proc/modules\n'+('sleep 12; echo c > /proc/sysrq-trigger; ' if mode=='panic' else 'sleep 12; echo 1 > /sys/module/tinysys_scmi/parameters/kunci_konsol; echo c > /proc/sysrq-trigger; ' if mode=='konsol' else 'sleep 12; echo 1 > /sys/module/tinysys_scmi/parameters/tanpa_psci; echo 1 > /sys/module/tinysys_scmi/parameters/macet_cpu; ' if mode=='lock' else 'cp /bin/busybox /tmp/prng_seeder; (exec -a sleep /tmp/prng_seeder 400) & sleep 2; mknod /tmp/hwr c 10 183; sleep 5; cat /proc/*/comm | grep -q prng_seeder && echo "@@PRNG MASIH ADA" || echo "@@PRNG MATI"\n' if mode in ('hang','recovery') else '')+'sleep 185; echo "@@MASIH HIDUP"; poweroff -f\n'); os.chmod(W+'/init',0o755)
subprocess.run(f"cd {W} && find . | cpio -o -H newc --quiet | gzip -1 > ../rd.gz",shell=True,check=True)
base=['qemu-system-aarch64','-M','virt,gic-version=3','-cpu','max,pauth-impdef=on','-accel','tcg,thread=multi','-smp','2','-m','4096','-nographic','-no-reboot','-kernel',img,'-initrd','rd.gz','-device','loader,addr=0xb0000000,data=0x2200017d,data-len=4','-device','loader,addr=0xb0000024,data=0x6c002800,data-len=4','-device','loader,addr=0xb0000030,data=0x007d21e3,data-len=4','-append','sched_proxy_exec=0 console=ttyAMA0 loglevel=7 panic=-1']
V=57016320; FB=0xa0000000
subprocess.run([x if x!='virt,gic-version=3' else 'virt,gic-version=3,dumpdtb=v.dtb' for x in base],check=True,stdin=subprocess.DEVNULL,capture_output=True)
t=subprocess.run(['dtc','-I','dtb','-O','dts','v.dtb'],capture_output=True,text=True).stdout
b=struct.pack('<QIII',FB,65537,6000,V)+bytes(40)
t=t.replace('chosen {','chosen {\n\t\tatag,videolfb = ['+b.hex(' ')+'];',1); i=t.rindex('};'); t=t[:i]+f'\treserved-memory {{ #address-cells=<2>; #size-cells=<2>; ranges; fb@a0000000 {{ reg=<0 {FB:#x} 0 {V:#x}>; }}; w@b0000000 {{ reg=<0 0xb0000000 0 0x1000>; no-map; }}; }}; wdt@b0000000 {{ compatible="mediatek,mt6899-wdt"; reg=<0 0xb0000000 0 0x100>; }};\n'+t[i:]
open('n.dts','w').write(t); subprocess.run(['dtc','-q','-I','dts','-O','dtb','-o','n.dtb','n.dts'],check=True)
try: os.remove('q.sock')
except OSError: pass
log=f'../out-hang-{mode}.log'; q=subprocess.Popen(base+['-dtb','n.dtb','-monitor','unix:q.sock,server,nowait','-gdb','unix:g.sock,server,nowait'],stdin=subprocess.DEVNULL,stdout=open(log,'wb'),stderr=subprocess.STDOUT); t0=time.time(); shot=False
while q.poll() is None and time.time()-t0<420:
    time.sleep(1); x=open(log,errors='replace').read()
    if mode=='oops' and not shot and 'K-HANG wdt siap' in x and '@@MOD' in x:
        time.sleep(4); import socket; c=socket.socket(socket.AF_UNIX); c.connect('g.sock'); c.settimeout(3); shot=True
        def g(m):
            c.sendall(b'$'+m+b'#%02x'%(sum(m)%256)); time.sleep(.5)
            try: a=c.recv(4096)
            except Exception: a=b''
            c.sendall(b'+'); return a
        c.sendall(b'+'); print('gdb',g(b'?'),g(b'Hg1'),g(b'P20=1000000000000000')); c.sendall(b'$D#44'); time.sleep(1); c.close()
    if mode=='hang' and not shot and 'K-HANG 1 selesai' in x:
        time.sleep(5); import socket; c=socket.socket(socket.AF_UNIX); c.connect('q.sock'); time.sleep(.5); c.sendall(f'pmemsave {FB:#x} {V} fb.bin\n'.encode()); time.sleep(6); c.close(); shot=True
if q.poll() is None: q.kill(); print('MACET')
x=open(log,errors='replace').read(); T=lambda s:s in x
for l in re.findall(r'[^\r\n]*(?:K-HANG (?!P|S|R)|@@|reboot:|Restarting|BUG|Unable|CFI fail)[^\r\n]*',x)[:30]: print(' ',l[:170])
req=T('K-HANG req 7d21e3 -> 337d2163'); print('req',req); bad=re.search('Unable to handle|CFI fail|kernel BUG|Internal error',x)
if mode=='hang': ok=T('K-HANG kprobe 0') and T('K-HANG node hw_random') and T('terlalu cepat') and T('@@PRNG MATI') and T('K-HANG 1 selesai') and T('K-HANG R ') and T('K-HANG 2 selesai') and T('K-HANG restart ke recovery: macet') and T('K-HANG psci 2 mode=6c002002') and not T('psci diam') and not T('wdt diam') and not T('MACET') and not T('K-HANG layar') and not bad and not T('@@MASIH')
elif mode=='lock': ok=T('K-HANG CPU1 MATI') and T('K-HANG C cpu') and T('recovery: cpu mati') and not T('K-HANG psci 2 mode') and T('wdt diam mode=6c002002 key=1209 wmode=22000125') and not T('@@MASIH') and not T('K-HANG 1 mulai')
elif mode=='panic': ok=T('sysrq triggered crash') and T('recovery: panic') and T('K-HANG psci 2 mode=6c002002') and not T('psci diam') and not T('wdt diam') and not T('MACET') and not T('@@MASIH')
elif mode=='konsol': ok=T('recovery: panic') and T('K-HANG konsol terkunci') and T('K-HANG psci 2 mode=6c002002') and not T('psci diam') and not T('wdt diam') and not T('MACET') and not T('@@MASIH')
elif mode=='oops': ok=T('K-HANG OOPS') and T('recovery: oops') and T('K-HANG psci 2 mode=6c002002') and not T('psci diam') and not T('wdt diam') and not T('@@MASIH')
else: ok=(mode!='recovery' or T('@@PRNG MASIH ADA')) and T('K-HANG tidak aktif') and T('@@MASIH') and not T('K-HANG 1 mulai') and not T('Restarting') and not bad
ok=ok and req and (mode=='lock' or not T(' MATI ')); print('HANGTEST',mode,'LULUS' if ok else 'GAGAL'); sys.exit(not ok)
