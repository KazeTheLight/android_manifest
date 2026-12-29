import json
p=json.load(open('pos.json')); a=open('asal.img','rb'); b=open(__import__('sys').argv[1],'rb'); import os
E=[(12520336,62976),(8772080,4240),(8776456,48),(8766224,5856),(8776320,136),(8776504,24)]; R=[(p['super']+o*512,p['super']+(o+n)*512) for o,n in E]; bad=0; S=p['super']; n=0
def data(f,at): 
    try: s=os.lseek(f.fileno(),at,os.SEEK_DATA); return s,os.lseek(f.fileno(),s,os.SEEK_HOLE)
    except OSError: return None
at=S
while True:
    x=[d for d in(data(a,at),data(b,at)) if d]
    if not x: break
    s=min(d[0] for d in x)//4096*4096; e=min(max(d[1] for d in x),s+(1<<20)); a.seek(s); b.seek(s); u=a.read(e-s); v=b.read(e-s)
    if u!=v:
        for k in range(0,e-s,4096):
            if u[k:k+4096]!=v[k:k+4096] and not any(q<=s+k<w for q,w in R): bad+=1
    n+=e-s; at=e
print('@@ super di luar dua partisi: diperiksa',n>>20,'MB, blok berubah',bad)