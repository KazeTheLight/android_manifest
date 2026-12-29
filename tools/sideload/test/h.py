import os,zipfile,hashlib,subprocess as S,re
z=zipfile.ZipFile('ok.zip'); c=z.read('kernel.conf').decode(); os.makedirs('zd',exist_ok=True)
def tulis(n,conf,ganti={}):
    with zipfile.ZipFile('zd/'+n,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as o:
        for i in z.infolist(): b=conf.encode() if i.filename=='kernel.conf' else ganti.get(i.filename) or z.read(i.filename); j=zipfile.ZipInfo(i.filename); j.external_attr=i.external_attr; j.compress_type=8; o.writestr(j,b)
b=bytearray(z.read('isi.xz')); b[len(b)//2]^=1; tulis('rusak.zip',c,{'isi.xz':bytes(b)})
# siap.zip: the same five images with the same SHA-256, but stored ready made, and besar.zip: a correct image that does not fit.
# Cases that are not about the rebuilding use them, because compressing again takes an hour in emulation. The normal case uses the real zip.
P=['vendor_boot','boot','init_boot']; rd=lambda f:open(f,'rb').read(); X=b'#!/system/bin/sh\nfor a; do case $a in *.img) mv pra_$a $a ;; esac; done\n'
def siap(n,vd,conf):
    a=[(p+'.img',rd('gambar/'+p+'.img')) for p in P]+[('pra_vendor_dlkm.img',vd),('pra_system_dlkm.img',rd('gambar/system_dlkm.img')),('lpmap',rd('lpmap')),('mkfs.erofs',X)]
    r='dir x_vendor_dlkm\ndir x_system_dlkm\n'+''.join(f'out {f}\nraw {len(b)}\n' for f,b in a)
    tulis(n,conf,{'resep':r.encode(),'isi.xz':S.run('xz -0 -T0 --check=crc32',shell=True,check=True,input=b''.join(b for f,b in a),stdout=S.PIPE).stdout})
v=rd('gambar/vendor_dlkm.img'); siap('siap.zip',v,c); v=v.ljust(36634624,b'\0')
siap('besar.zip',v,re.sub(r'SHA_vendor_dlkm=.*',f'SHA_vendor_dlkm={hashlib.sha256(v).hexdigest()}',re.sub(r'LEN_vendor_dlkm=.*',f'LEN_vendor_dlkm={len(v)}',c)))
os.link('ok.zip','zd/ok.zip') if not os.path.exists('zd/ok.zip') else None
S.run('cp lpmap zd/',shell=True,check=True)
def acak(n,s): open(n,'wb').write(os.urandom(s))
acak('p_boot',67108864); acak('p_init_boot',8388608); acak('p_vendor_boot',67108864); S.run('cp p_boot zd/boot-lama.img; cp p_boot boot-lama.img',shell=True)
S.run('rm -f p_meta p_zips; truncate -s 73400320 p_meta; mkdir -p md/ota; : > md/ota/state; mkfs.ext4 -q -d md p_meta; truncate -s 400M p_zips; mkfs.ext4 -q -d zd p_zips',shell=True,check=True)
MB=1<<20; L=[('boot_a','p_boot',64*MB),('init_boot_a','p_init_boot',8*MB),('vendor_boot_a','p_vendor_boot',64*MB),('metadata','p_meta',70*MB),('zips','p_zips',400*MB),('super',None,12884901888)]
S.run('rm -f disk.img; truncate -s 14000M disk.img',shell=True); at=8*MB; t='label: gpt\nunit: sectors\nsector-size: 4096\n\n'; pos={}
for n,f,s in L: t+=f'start={at//4096}, size={s//4096}, name={n}\n'; pos[n]=at; at+=s
import struct,zlib,uuid
TY=uuid.UUID('0fc63daf-8483-4772-8e79-3d69d8477de4').bytes_le; N=14000*MB//4096
ent=b''.join(TY+uuid.uuid4().bytes_le+struct.pack('<QQQ',pos[n]//4096,(pos[n]+s)//4096-1,0)+n.encode('utf-16le').ljust(72,b'\0') for n,f,s in L).ljust(16384,b'\0'); G=uuid.uuid4().bytes_le
def hdr(me,other,tab):
    h=lambda c:struct.pack('<8sIIIIQQQQ16sQIII',b'EFI PART',0x10000,92,c,0,me,other,6,N-6,G,tab,128,128,zlib.crc32(ent)); return h(zlib.crc32(h(0)))
with open('disk.img','r+b') as d:
    d.seek(446); d.write(struct.pack('<B3sB3sII',0,b'\0\2\0',0xee,b'\xff'*3,1,N-1)); d.seek(510); d.write(b'\x55\xaa'); d.seek(4096); d.write(hdr(1,N-1,2)); d.seek(8192); d.write(ent); d.seek((N-5)*4096); d.write(ent); d.seek((N-1)*4096); d.write(hdr(N-1,1,N-5))
with open('disk.img','r+b') as d:
    for n,f,s in L:
        if f:
            q=open(f,'rb').read()
            for o in range(0,len(q),MB):
                if q[o:o+MB].strip(b'\0'): d.seek(pos[n]+o); d.write(q[o:o+MB])
            os.remove(f)
    d.seek(pos['super']); d.write(open('super-1M.bin','rb').read())
    for off,n in((12520336,62976),(8772080,4240),(8776456,48),(8766224,5856),(8776320,136),(8776504,24)): d.seek(pos['super']+off*512); d.write(os.urandom(n*512))
import json; json.dump(pos,open('pos.json','w'))