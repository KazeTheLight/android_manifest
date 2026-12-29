# swap-root-module.py ROOTED_INIT_BOOT KERNELSU_KO OUT : put another kernelsu.ko into a patched init_boot, change nothing else
# ROOTED_INIT_BOOT was patched by the manager app on the owner's phone. It is not in this repository.
import sys,re,struct,hashlib
from bootimg import *
a,ko,o=sys.argv[1:4]; b=rd(a); k=rd(ko); n,=struct.unpack_from('<I',b,12); P=lambda x:(x+4095)//4096*4096
ram,_=dec(b[4096:4096+n]); es=cpio(ram); names=[e[0] for e in es]; assert names.count('kernelsu.ko')==1 and 'init.real' in names,'not a patched init_boot'
for e in es:
    if e[0]=='kernelsu.ko': e[2]=k
c=enc(mk(es)); h=bytearray(b[:4096]); struct.pack_into('<I',h,12,len(c)); z,d=avb(bytes(h)+c.ljust(P(len(c)),b'\0'),b); open(o,'wb').write(z)
y=rd(o); m,=struct.unpack_from('<I',y,12); E=cpio(dec(y[4096:4096+m])[0]); X=cpio(ram)
assert [e[0] for e in E]==names and all(p[1][1:5]==q[1][1:5] for p,q in zip(E,X)) and [i for i in range(4096) if y[i]!=b[i] and not 12<=i<16]==[]
print('changed:',[p[0] for p,q in zip(E,X) if p[2]!=q[2]],'| vermagic',[v.decode() for v in re.findall(rb'vermagic=([^\0]+)',k)],'| hash updated',bool(d),'|',hashlib.sha256(y).hexdigest()[:16])
