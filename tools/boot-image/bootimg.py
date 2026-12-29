# bootimg.py : read and write Android boot images (header v4, legacy LZ4 ramdisks, unsigned AVB footer). Needs the python module lz4.
import struct,hashlib
import lz4.block as L
CH=8<<20
rd=lambda p:open(p,'rb').read()
def dec(b):
    assert b[:4]==b'\x02\x21\x4c\x18'; o=4; x=[]
    while o+4<=len(b):
        n,=struct.unpack_from('<I',b,o)
        if n==0 or o+4+n>len(b): break
        x.append(L.decompress(b[o+4:o+4+n],uncompressed_size=CH)); o+=4+n
    return b''.join(x),o
def enc(i):
    r=[b'\x02\x21\x4c\x18']
    for a in range(0,len(i),CH):
        c=L.compress(i[a:a+CH],mode='high_compression',compression=12,store_size=False); r.append(struct.pack('<I',len(c))+c)
    return b''.join(r)
def avb(body,old):
    f=bytearray(old[-64:]); assert f[:4]==b'AVBf'; o,vo,vs=struct.unpack('>QQQ',f[12:36]); v=bytearray(old[vo:vo+vs])
    au,_=struct.unpack('>QQ',v[12:28]); alg,=struct.unpack('>I',v[28:32]); do,ds=struct.unpack('>QQ',v[96:112]); p=256+au+do; e=p+ds; done=0
    while p<e and alg==0:   # unsigned: the hash can be corrected
        t,n=struct.unpack_from('>QQ',v,p)
        if t==2:
            nl,sl,dl=struct.unpack_from('>III',v,p+56); q=p+132+nl; struct.pack_into('>Q',v,p+16,len(body)); v[q+sl:q+sl+dl]=hashlib.sha256(bytes(v[q:q+sl])+body).digest(); done=1
        p+=16+n
    struct.pack_into('>QQQ',f,12,len(body),len(body),vs); r=(body+bytes(v)).ljust(len(old)-64,b'\0')+bytes(f); assert len(r)==len(old),'terlalu besar'; return r,done
def cpio(c):
    p=0; r=[]
    while True:
        assert c[p:p+6]==b'070701',p; v=[int(c[p+6+8*k:p+14+8*k],16) for k in range(13)]; nm=c[p+110:p+110+v[11]-1].decode(); q=(p+110+v[11]+3)//4*4
        if nm=='TRAILER!!!': return r
        r.append([nm,v,c[q:q+v[6]]]); p=(q+v[6]+3)//4*4
def mk(es):
    o=bytearray(); ino=300000
    for nm,v,d in es+[['TRAILER!!!',[0,0,0,0,1]+[0]*8,b'']]:
        v=list(v); v[0]=ino; ino+=1; v[6]=len(d); v[11]=len(nm.encode())+1; v[12]=0
        o+=b'070701'+b''.join(b'%08x'%x for x in v)+nm.encode()+b'\0'; o+=b'\0'*(-len(o)%4); o+=d; o+=b'\0'*(-len(o)%4)
    return bytes(o.ljust((len(o)+255)//256*256,b'\0'))
