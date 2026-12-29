# Do the V4L2 ioctl handlers still read their second argument (NULL on 6.18)?
import subprocess,sys,os,re
root,mode=sys.argv[1],sys.argv[2]; P=dict(l.split() for l in open('mods.txt')); bad=0; seen=0; miss=[]
def dis(m):
    o=subprocess.run(['objdump','-dr','--no-show-raw-insn',os.path.join(root,P[m])],capture_output=True,text=True,check=True).stdout; d={}; c=None
    for l in o.split('\n'):
        x=re.match(r'^[0-9a-f]+ <([^>]+)>:',l)
        if x: c=d.setdefault(x[1],[]); continue
        if c is not None and '\t' in l: c.append(l.strip().split('\t',1)[1] if ':\t' in l else l.strip())
    return d
def reads(ins):
    for i in ins:
        i=i.replace('\t',' ')
        if 'R_AARCH64' in i: continue
        op,_,a=i.partition(' '); a=a.split('//')[0].split(';')[0]; ops=[y.strip() for y in a.split(',')]
        if op in('bl','blr','b','ret'): return None
        src=a if op.startswith(('st','cb','tb','cmp','cmn','tst','ccmp')) else ','.join(ops[1:])
        if re.search(r'\b[xw]1\b',src): return i
        if re.fullmatch(r'[xw]1',ops[0]) or (op.startswith('ldp') and re.fullmatch(r'[xw]1',ops[1])): return None
    return None
for l in open('fh.txt'):
    m,*hs=l.split(); d=dis(m); print('##',m,len(hs))
    for h in hs:
        fs=[k for k in d if k==h or re.match(re.escape(h)+r'\.(?!cold)',k)]
        if not fs: miss.append(m+':'+h); print('  tidak ada simbol',h); continue
        for k in fs:
            seen+=1; r=reads(d[k])
            if r: bad+=1; print('  PAKAI NULL',k,'|',r)
d=dis('camera_dpe_isp8'); t='\n'.join('\n'.join(v) for v in d.values()); dpe='v4l2_fh_add' in t and 'v4l2_fh_del' in t; print('DPE file handle',dpe)
sz={}
for m in('ccmni','ccci_dpmaif'):
    for k,v in dis(m).items():
        for i,x in enumerate(v):
            if 'R_AARCH64_CALL26' in x and x.split()[-1]=='register_sysctl_sz':
                z=[y for y in v[max(0,i-14):i] if re.match(r'mov\s+[wx]2, #',y)]; sz[m]=int(re.search(r'#(0x[0-9a-f]+|\d+)',z[-1])[1],0) if z else None
print('ukuran tabel sysctl',sz)
print('HASIL diperiksa',seen,'memakai NULL',bad,'tanpa simbol',len(miss))
good=seen>=40 and bad==0 and dpe and set(sz.values())=={1} and len(sz)==2
old=bad>=30 and not dpe and set(sz.values())=={2}
print('LULUS' if good else 'BUG TERDETEKSI' if old else 'TIDAK JELAS'); sys.exit(0 if (old if mode=='fhold' else good) else 1)
