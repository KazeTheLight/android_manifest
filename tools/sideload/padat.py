# padat.py DIR OUT TOOLS : make OUT/isi.xz and OUT/resep from the five images in DIR (NAME.img, trees x_NAME and fc_NAME of the dlkm images).
# Everything that is LZ4 inside the images goes in uncompressed, so that xz sees the content. buka.c does the way back.
#   TOOLS   directory with the static arm64 lpmap and mkfs.erofs; they travel in the same stream
import sys,os,struct,subprocess as S,hashlib
from concurrent.futures import ThreadPoolExecutor
import lz4.block as L
d,out,tl=sys.argv[1:4]; os.makedirs(out,exist_ok=True); CH=8<<20; MG=b'\x02\x21\x4c\x18'; st=bytearray(); R=[]
rd=lambda f:open(f,'rb').read()
def enc(raw):
    r=[MG]
    for a in range(0,len(raw),CH): c=L.compress(raw[a:a+CH],mode='high_compression',compression=12,store_size=False); r.append(struct.pack('<I',len(c))+c)
    return b''.join(r)
def dec(b,o):
    s=o; o+=4; x=[]
    while o+4<=len(b):
        n,=struct.unpack_from('<I',b,o)
        if n==0 or n>CH+CH//200 or o+4+n>len(b): break
        try: x.append(L.decompress(b[o+4:o+4+n],uncompressed_size=CH))
        except Exception: break
        o+=4+n
        if len(x[-1])<CH: break
    return b''.join(x),o
def add(op,b):
    if not b: return
    st.extend(b); R.append(f'{op} {len(b)}')
def align():
    n=-len(st)%4096
    if n: add('skip',b'\0'*n)
def plain(b):
    # long runs of zeros are written, not stored
    p=0
    while p<len(b):
        q=b.find(b'\0'*65536,p)
        if q<0: add('raw',b[p:]); return
        e=q
        while e<len(b) and b[e:e+4096]==b'\0'*len(b[e:e+4096]): e+=4096
        e=min(e,len(b)); add('raw',b[p:q]); R.append(f'zero {e-q}'); p=e
def image(n):
    b=rd(f'{d}/{n}.img'); R.append(f'out {n}.img'); p=0
    while True:
        q=b.find(MG,p)
        if q<0: break
        raw,e=dec(b,q)
        if len(raw)>1<<20 and enc(raw)==b[q:e]: plain(b[p:q]); align(); add('lz4',raw); p=e; print(n,'lz4',e-q,'->',len(raw))
        else:
            print(n,'cannot be reproduced at',q,len(raw)); plain(b[p:q+4]); p=q+4
    align(); plain(b[p:])
def tree(n):
    r=f'{d}/x_{n}'
    for a,ds,fs in os.walk(r):
        ds.sort(); R.append('dir '+os.path.relpath(a,d))
        for f in sorted(fs): x=f'{a}/{f}'; assert not os.path.islink(x); align(); R.append('out '+os.path.relpath(x,d)); add('raw',rd(x))
tree('vendor_dlkm'); tree('system_dlkm');
UU={'vendor_dlkm':'-zlz4hc,12 -T1230768000 -U19d713bc-aec6-5825-b851-75e68e99fc4e --all-root','system_dlkm':'-zlz4hc,12 -C16384 -T1230768000 -U637eebeb-5e1c-5e30-9ec0-bdd3b501fe7b --all-root'}
open(out+'/erofs','w').write(''.join(f'EROFS_{k}="{v}"\n' for k,v in UU.items()))
for n,f in(('lpmap',tl+'/lpmap'),('mkfs.erofs',tl+'/mkfs.erofs'),('fc_vendor_dlkm',d+'/fc_vendor_dlkm'),('fc_system_dlkm',d+'/fc_system_dlkm')): align(); R.append('out '+n); add('raw',rd(f))
image('vendor_boot'); image('boot'); image('init_boot')
open(out+'/resep','w').write('\n'.join(R)+'\n'); open(out+'/isi.raw','wb').write(st); print('raw',len(st))
W=min(384,-(-len(st)//(1<<20))); V=[f'--arm64 --lzma2=dict={W}MiB,lc={a},lp={b},pb={c},mode=normal,nice=273,mf=bt4,depth=512' for a,b,c in((2,2,2),(3,0,2))]
def go(i): S.run(f'xz -T1 --check=crc32 -c {V[i]} < {out}/isi.raw > {out}/isi.{i}',shell=True,check=True); return os.path.getsize(f'{out}/isi.{i}'),i
with ThreadPoolExecutor(2) as e: z=sorted(e.map(go,range(len(V))))
for n,i in z: print(n,V[i])
os.replace(f'{out}/isi.{z[0][1]}',out+'/isi.xz')
for f in os.listdir(out):
    if f.startswith('isi.') and f!='isi.xz': os.remove(f'{out}/{f}')
