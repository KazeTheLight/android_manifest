# make-zip.py OUT.zip LPMAP TITLE NOTE BUILD IMAGE=FILE... : kernel package for adb sideload on klee
#   e.g. boot=klee-boot.img vendor_boot=... init_boot=... vendor_dlkm=... system_dlkm=...
import sys,os,hashlib,zipfile
out,lp,title,note,build,*im=sys.argv[1:]; I=dict(x.split('=',1) for x in im); order=['vendor_dlkm','system_dlkm','init_boot','vendor_boot','boot']
assert set(I)==set(order),'all five images belong together: '+' '.join(order); assert not any(c in title+note for c in '"$`\\')
D={p:open(I[p],'rb').read() for p in order}
assert all(D[p][:8]==b'ANDROID!' for p in('boot','init_boot')) and D['vendor_boot'][:8]==b'VNDRBOOT' and all(D[p][1024:1028]==b'\xe2\xe1\xf5\xe0' for p in('vendor_dlkm','system_dlkm')),'wrong kind of image'
c=f'TITLE="{title}"\nNOTE="{note}"\nDEVICE=klee\nBUILD={build}\nPARTS="{" ".join(order)}"\n'+''.join(f'SHA_{p}={hashlib.sha256(D[p]).hexdigest()}\nLEN_{p}={len(D[p])}\n' for p in order)
H=os.path.dirname(os.path.abspath(__file__)); rd=lambda f:open(f,'rb').read()
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    def put(n,b,m=0o644): i=zipfile.ZipInfo(n,(2009,1,1,0,0,0)); i.external_attr=(0o100000|m)<<16; i.compress_type=zipfile.ZIP_DEFLATED; z.writestr(i,b)
    put('META-INF/com/google/android/update-binary',rd(H+'/update-binary').replace(b'\r\n',b'\n'),0o755); put('META-INF/com/google/android/updater-script',b'# see update-binary\n'); put('kernel.conf',c.encode()); put('tools/lpmap',rd(lp),0o755)
    for p in order: put(f'images/{p}.img',D[p])
z=zipfile.ZipFile(out); assert z.testzip() is None and all(hashlib.sha256(z.read(f'images/{p}.img')).digest()==hashlib.sha256(D[p]).digest() for p in order); print(out,os.path.getsize(out),hashlib.sha256(rd(out)).hexdigest())
