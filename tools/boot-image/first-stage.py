# first-stage.py VENDOR_BOOT INIT_BOOT OUTDIR : initrds that let the phone's own init load the modules in QEMU
# INIT_BOOT is the unpatched one of the ROM. Modules that need MediaTek hardware (not-in-qemu.txt) are left out,
# with everything that depends on them. Run the result with first-stage.sh.
import sys,os,struct
from bootimg import *
R=lambda x:(x+4095)//4096*4096
b=rd(sys.argv[1]); g=rd(sys.argv[2]); O=sys.argv[3]; os.makedirs(O,exist_ok=True)
vrs,=struct.unpack_from('<I',b,24); ds,=struct.unpack_from('<I',b,2100); ts,tn,te,bc=struct.unpack_from('<4I',b,2112); t=4096+R(vrs)+R(ds); fr=struct.unpack_from('<III',b,t)
es=cpio(dec(b[4096+fr[1]:4096+fr[1]+fr[0]])[0]); rs,=struct.unpack_from('<I',g,12); gen=g[4096:4096+rs]; bcf=b[t+R(ts):t+R(ts)+bc].rstrip(b'\0').decode()
N=lambda x:x.split('/')[-1].replace('.ko','').replace('-','_'); D={e[0]:e for e in es}; dep={}
for l in D['lib/modules/modules.dep'][2].decode().splitlines(): k,v=l.split(':'); dep[N(k)]={N(x) for x in v.split()}
skip={N(x) for x in open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'not-in-qemu.txt')).read().split()}
while True:
    a={k for k,v in dep.items() if v&skip}-skip
    if not a: break
    skip|=a
for f in('lib/modules/modules.load','lib/modules/modules.load.recovery'):
    X=D[f][2].decode().split('\n'); K=[x for x in X if N(x) not in skip]; D[f][2]='\n'.join(K).encode(); print(f,len([x for x in X if x]),'tested',len([x for x in K if x]))
D['lib/modules/modules.softdep'][2]=b'\n'.join(l for l in D['lib/modules/modules.softdep'][2].split(b'\n') if not any(N(w) in skip for w in l.decode().split()))
base=enc(mk(es))+gen; rec=[]
v=lambda m:[0,m,0,0,1]+[0]*8
rec=mk([['system',v(0o40755),b''],['system/bin',v(0o40755),b''],['system/bin/recovery',v(0o100755),b'x']])
for m,x,pre in(('normal','androidboot.force_normal_boot=1\n',b''),('recovery','',rec)):
    d=(bcf+x+'androidboot.hardware=mt6899\nandroidboot.slot_suffix=_a\n').encode()+b'\0'; B=pre+base; d+=b'\0'*(-(len(B)+len(d))%4)
    open(O+'/initrd-'+m,'wb').write(B+d+struct.pack('<II',len(d),sum(d)&0xffffffff)+b'#BOOTCONFIG\n')
