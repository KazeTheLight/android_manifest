# dist.py OUT DEST STRIP : hand a finished 7.4 build to the ROM, all files flat in DEST
#   Image Image.lz4 System.map *.ko dtb.img dtbo.img system_dlkm.modules.load
# rom/modules.txt names the modules that were tested on the phone. The ROM puts those of system_dlkm.modules.load
# into system_dlkm and all others into vendor_dlkm; the lists of what is loaded are in the device tree.
import os,shutil,struct,subprocess as S,sys
from concurrent.futures import ThreadPoolExecutor
out,dest,strip=sys.argv[1:4]; here=os.path.dirname(os.path.abspath(__file__)); nrm=lambda f:os.path.basename(f)[:-3].replace('-','_')
want={}; part=None
for l in open(here+'/modules.txt'):
    l=l.split('#')[0].strip()
    if l.startswith('['): part=l[1:-1]
    elif l: want[l]=part
ko={}
for r in ('kernel','modules','device','vendor-modules'):    # a later one wins, but the common kernel's own modules stay
    for d,_,fs in os.walk(f'{out}/{r}'):
        for f in fs:
            if f.endswith('.ko') and not (r=='modules' and nrm(f) in ko): ko[nrm(f)]=(r,f'{d}/{f}')
miss=sorted(m for m in want if nrm(m) not in ko)
if miss: sys.exit('klee kernel: modules that were not built: '+' '.join(miss))
for f in os.listdir(dest):
    if f.endswith('.ko'): os.remove(f'{dest}/{f}')
def one(m):
    r,f=ko[nrm(m)]; assert os.path.basename(f)==m,(m,f)
    # BTF only serves BPF tracing and takes a lot of room in vendor_dlkm
    S.run([strip,'--strip-debug',*([] if r=='kernel' else ['-R','.BTF','-R','.BTF.base']),'-o',f'{dest}/{m}',f],check=True)
with ThreadPoolExecutor(os.cpu_count()) as e: list(e.map(one,want))
B=out+'/kernel/arch/arm64/boot/'
for f in (B+'Image',B+'Image.lz4',out+'/kernel/System.map'): shutil.copy(f,dest)
open(dest+'/system_dlkm.modules.load','w').write(''.join(m+'\n' for m in want if want[m]=='system_dlkm'))
def table(name,dtb):    # the image format of mkdtboimg with one entry
    b=open(dtb,'rb').read(); assert b[:4]==b'\xd0\x0d\xfe\xed'
    open(f'{dest}/{name}','wb').write(struct.pack('>8I',0xd7b7ab1e,64+len(b),32,32,1,32,2048,0)+struct.pack('>8I',len(b),64,0,0,0,0,0,0)+b)
D=out+'/dtb/'; table('dtb.img',D+'xiaomi_mt6899_common.dtb'); table('dtbo.img',D+'klee.dtb')
print(f'klee kernel: {len(want)} modules, Image, dtb and dtbo are in {dest}')
