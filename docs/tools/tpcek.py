# compare the KCFI type hash of every {tracepoint name, probe} table entry with what the tracepoint calls
import struct,os,sys,re,glob
from concurrent.futures import ProcessPoolExecutor as T
H=os.path.expanduser
class E:
    def __init__(s,p):
        s.b=b=open(p,'rb').read(); so,=struct.unpack_from('<Q',b,0x28); es,n,si=struct.unpack_from('<HHH',b,0x3a)
        s.h=[struct.unpack_from('<IIQQQQIIQQ',b,so+k*es) for k in range(n)]; st=s.d(si); s.n=[st[x[0]:st.index(b'\0',x[0])].decode() for x in s.h]
        s.sy=[]
        for k,x in enumerate(s.h):
            if x[1]==2:
                t=s.d(x[6]); d=s.d(k)
                for o in range(0,len(d),24):
                    a,i,ot,sh,v,z=struct.unpack_from('<IBBHQQ',d,o); s.sy.append((t[a:t.index(b'\0',a)].decode(),i&15,sh,v,z))
    def d(s,k): x=s.h[k]; return b'' if x[1]==8 else s.b[x[4]:x[4]+x[5]]
def movk(code):
    lo=hi=None
    for o in range(0,len(code)-7,4):
        a,c=struct.unpack_from('<II',code,o)
        if a&0xFFE0001F==0x72800011 and c&0xFFE0001F==0x72A00011: return ((c>>5)&0xffff)<<16|((a>>5)&0xffff)
def iters(p,vm=False):
    e=E(p); r={}
    for nm,ty,sh,v,z in e.sy:
        if nm.startswith('__traceiter_') and ty==2 and 0<sh<len(e.h):
            x=e.h[sh]; o=x[4]+v-(x[3] if vm else 0); h=movk(e.b[o:o+max(z,4)]); 
            if h is not None: r[nm[12:]]=h
    return r
def tab(p):
    e=E(p); out=[]
    for k,x in enumerate(e.h):
        if x[1]!=4: continue
        t=x[7]; tn=e.n[t]
        if not re.match(r'\.(data|rodata|init\.data|bss)',tn): continue
        d=e.d(k); R=sorted((struct.unpack_from('<Q',d,o)[0],struct.unpack_from('<Q',d,o+8)[0],struct.unpack_from('<q',d,o+16)[0]) for o in range(0,len(d),24)); ss=[];fn=[]
        for off,info,ad in R:
            if info&0xffffffff!=257: continue
            nm,ty,sh,v,z=e.sy[info>>32]
            if not 0<sh<len(e.h): continue
            a=v+ad
            if e.n[sh].startswith('.rodata') or '.str' in e.n[sh]:
                q=e.d(sh); 
                if 0<=a<len(q): 
                    m=re.match(rb'[a-z][a-z0-9_]{3,60}\0',q[a:a+64]); 
                    if m: ss.append((off,m[0][:-1].decode()))
            if e.h[sh][2]&4:
                q=e.d(sh); f=[s[0] for s in e.sy if s[1]==2 and s[2]==sh and s[3]==a]
                if f and a>=4: fn.append((off,f[0],struct.unpack_from('<I',q,a-4)[0]))
        for so,s in ss:
            for fo,f,h in fn:
                if fo-so==8: out.append((s,f,h,8))
    im=[s[0] for s in e.sy if s[2]==0 and re.match('tracepoint_probe_register|android_rvh_probe_register|for_each_kernel_tracepoint',s[0])]
    st=sorted({m.decode() for k,x in enumerate(e.h) if x[1]==1 and x[2]&2 for m in re.findall(rb'(?<=\0)[a-z][a-z0-9_]{4,60}(?=\0)',b'\0'+e.d(k))}) if im else []
    return os.path.basename(p),out,im,st
if __name__=='__main__':
    vm=[p for p in glob.glob(H('~/klee/t/art/src/out/dist/**/vmlinux'),recursive=True)][0]
    kos={}; 
    for r in ('~/klee/t/pack/w/vendor_dlkm','~/klee/t/pack/w/system_dlkm','~/klee/t/pack/out/vb','~/klee/src/out/dist/kernel_device_modules-6.18/mgk_64_k66_customer_modules_install.user'):
        for p in glob.glob(H(r)+'/**/*.ko',recursive=True): kos.setdefault(os.path.basename(p),p)
    with T(8) as x:
        X=x.submit(iters,vm,True); it={}
        for r in x.map(iters,kos.values(),chunksize=8): it.update(r)
        K=X.result(); it.update(K); print('tracepoint',len(it),'dari kernel',len(K),'modul',len(kos))
        bad=n=0; seen=set()
        for m,o,im,st in x.map(tab,kos.values(),chunksize=8):
            cov={s for s,_,_,_ in o}; lack=[s for s in st if s in it and s not in cov]
            if im and (lack or not o): print('MANUAL',m,'daftar lewat',im,'nama tp tanpa pasangan:',lack[:14])
            for s,f,h,ds in o:
                if s in it and (m,s,f) not in seen:
                    seen.add((m,s,f)); n+=1; ok=it[s]==h
                    if not ok or '-v' in sys.argv: print('OK  ' if ok else 'BEDA',m,s,f,'jarak',ds,hex(h),hex(it[s])); bad+=not ok
        print('pasangan',n,'beda',bad)
