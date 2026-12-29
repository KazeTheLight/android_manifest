# assemble.py PACK STOCK OUT TAG : make boot and vendor_boot, then read them back and compare
#   PACK   result of tools/pack (Image, vb/, vendor_dlkm.img, system_dlkm.img)
#   STOCK  boot.img and vendor_boot.img of the ROM on the phone. They are not in this repository.
# The recovery ramdisk, dtb, command line and bootconfig stay as they are in STOCK.
import sys,struct,os,re,hashlib
from bootimg import *
pk,st,out,tag=sys.argv[1:5]; os.makedirs(out,exist_ok=True)
# --- boot
b=rd(st+'/boot.img'); img=rd(pk+'/Image'); k,rs=struct.unpack_from('<II',b,8); P=lambda x:(x+4095)//4096*4096; assert rs==0
old,used=dec(b[4096:4096+k]); c=enc(img)
if k-used==4 and struct.unpack('<I',b[4096+used:4096+k])[0]==len(old): c+=struct.pack('<I',len(img))
h=bytearray(b[:4096]); struct.pack_into('<I',h,8,len(c)); nb,_=avb(bytes(h)+c.ljust(P(len(c)),b'\0'),b); f=f'{out}/{tag}-boot.img'; open(f,'wb').write(nb)
z=rd(f); n,=struct.unpack_from('<I',z,8); assert dec(z[4096:4096+n])[0]==img and [i for i in range(4096) if z[i]!=b[i]]==[i for i in(8,9,10,11) if z[i]!=b[i]]
ver=re.search(rb'Linux version (\S+)',img)[1].decode(); print('boot',ver,'kernel',n,'isi cocok')
# --- vendor_boot
b=rd(st+'/vendor_boot.img'); ps,=struct.unpack_from('<I',b,12); R=lambda x:(x+ps-1)//ps*ps; vrs,=struct.unpack_from('<I',b,24); hs,ds=struct.unpack_from('<II',b,2096); ts,tn,te,bc=struct.unpack_from('<4I',b,2112)
o=R(hs); ram=b[o:o+vrs]; dtb=b[o+R(vrs):o+R(vrs)+ds]; t=o+R(vrs)+R(ds); tab=bytearray(b[t:t+ts]); bcf=b[t+R(ts):t+R(ts)+bc]
fr=[struct.unpack_from('<III',tab,i*te) for i in range(tn)]; assert fr[0][2]==1 and fr[1][2]==2
plat,_=dec(ram[fr[0][1]:fr[0][1]+fr[0][0]]); rec=ram[fr[1][1]:fr[1][1]+fr[1][0]]; es=cpio(plat); M='lib/modules/'
keep=[e for e in es if not e[0].startswith(M)]; tpl=next(e[1] for e in es if e[0].endswith('.ko')); new=[[M+f,tpl,rd(f'{pk}/vb/{f}')] for f in sorted(os.listdir(pk+'/vb'))]
i=next(j for j,e in enumerate(keep) if e[0]=='lib/modules')+1; np=mk(keep[:i]+new+keep[i:]); cp=enc(np)
struct.pack_into('<II',tab,0,len(cp),0); struct.pack_into('<II',tab,te,len(rec),len(cp)); nr=cp+rec
h=bytearray(b[:o]); struct.pack_into('<I',h,24,len(nr)); pad=lambda x:x.ljust(R(len(x)),b'\0')
nv,d=avb(bytes(h)+pad(nr)+pad(dtb)+pad(bytes(tab))+pad(bcf),b); f=f'{out}/{tag}-vendor_boot.img'; open(f,'wb').write(nv)
z=rd(f); v2,=struct.unpack_from('<I',z,24); zr=z[o:o+v2]; zt=o+R(v2)+R(ds); a=struct.unpack_from('<III',z,zt); q=struct.unpack_from('<III',z,zt+te)
E2=cpio(dec(zr[a[1]:a[1]+a[0]])[0]); assert [(e[0],e[2]) for e in E2 if not e[0].startswith(M)]==[(e[0],e[2]) for e in keep] and all(x[1][1:5]==y[1][1:5] for x,y in zip([e for e in E2 if not e[0].startswith(M)],keep))
assert {e[0][len(M):]:e[2] for e in E2 if e[0].startswith(M)}=={f:rd(f'{pk}/vb/{f}') for f in os.listdir(pk+'/vb')}
assert zr[q[1]:q[1]+q[0]]==rec and z[o+R(v2):o+R(v2)+ds]==dtb and z[zt+R(ts):zt+R(ts)+bc]==bcf and z[28:2096]==b[28:2096]
print('vendor_boot ramdisk',vrs,'->',v2,'modul',sum(e[0].endswith('.ko') for e in E2),'recovery/dtb/cmdline/bootconfig sama, hash avb diperbarui',bool(d))
import shutil
for p in('vendor_dlkm','system_dlkm'): shutil.copy(f'{pk}/{p}.img',f'{out}/{tag}-{p}.img')
for f in sorted(os.listdir(out)): print(hashlib.sha256(rd(out+'/'+f)).hexdigest()[:16],os.path.getsize(out+'/'+f),f)
