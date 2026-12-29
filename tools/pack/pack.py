import glob
import json,os,subprocess as S,shutil,sys,re,hashlib
root=sys.argv[1]; J=json.load(open('lists.json')); path=J['path']; sets={k:set(v) for k,v in J['sets'].items()}
sh=lambda *a,**k:S.run(a,check=True,capture_output=True,text=True,**k).stdout
nrm=lambda f:os.path.basename(f)[:-3].replace('-','_')
DROP={'kheaders','gzvm','tls'}  # developer headers only; keeps system_dlkm below its stock size
for k in sets: sets[k]-=DROP
J['load']={k:[x for x in v if x.replace('-','_').removesuffix('.ko') not in DROP] for k,v in J['load'].items()}
allm=set().union(*sets.values()); W='w'; shutil.rmtree(W,ignore_errors=True)
ver=sh('modinfo','-F','vermagic',f"{root}/{path['mediatek_drm']}").split()[0]; print('versi',ver)
def tree(names,d):
    os.makedirs(d)
    for n in names:
        f=f'{d}/{os.path.basename(path[n])}'; S.run(['strip','--strip-debug',*(['-R','.BTF','-R','.BTF.base'] if 'customer_modules_install' in path[n] else []),'-o',f,f'{root}/{path[n]}'],check=True)  # BTF only serves BPF tracing; it does not fit vendor_dlkm on 7.3
        assert sh('modinfo','-F','vermagic',f).split()[0]==ver,n
# dependency map from every candidate module
EXTRA={'page_pool','crc_ccitt','libarc4','gnss','netfs'}
for x in ('modules.order','modules.builtin'): pass
D=f'{W}/all/lib/modules/{ver}'; tree(allm|EXTRA,D)
vs=[os.path.join(d,'vmlinux.symvers') for d,_,f in os.walk(root) if 'vmlinux.symvers' in f and '_kernel_aarch64' in d][0]; print('symvers',vs)
e=S.run(['depmod','-e','-E',vs,'-b',f'{W}/all',ver],capture_output=True,text=True).stderr
bad=[l for l in e.splitlines() if 'needs unknown' in l or 'disagrees' in l]; print('simbol tak terpenuhi / beda CRC',len(bad)); print('\n'.join(bad[:40])); assert not bad
dep={}
for l in open(D+'/modules.dep'):
    k,v=l.split(':'); dep[nrm(k.strip())]=[nrm(x) for x in v.split()]
fn={n:os.path.basename(path[n]) for n in path}
add={}
for part,see in(('vb',()),('system_dlkm',()),('vendor_dlkm',('system_dlkm',))):
    for n in list(sets[part]):
        for d in dep[n]:
            if d not in sets[part] and not any(d in sets[s] for s in see): add.setdefault(part,set()).add(d)
    sets[part]|=add.get(part,set())
assert set().union(*add.values())<=EXTRA|sets['vb']|sets['system_dlkm'],add
print('ditambah karena dependensi',{k:sorted(v) for k,v in add.items()})
pre={'vb':'/lib/modules/','vendor_dlkm':'/vendor_dlkm/lib/modules/','system_dlkm':'/system_dlkm/lib/modules/'}
def where(part,d): return pre[part] if d in sets[part] else pre['system_dlkm']
def meta(part,d):
    b=f'{W}/m_{part}/lib/modules/{ver}'; tree(sets[part],b); S.run(['depmod','-b',f'{W}/m_{part}',ver],capture_output=True)
    for f in os.listdir(b):
        if f.endswith('.ko'): shutil.copy(f'{b}/{f}',d)
    for f in('modules.alias','modules.softdep'): shutil.copy(f'{b}/{f}',d)
    open(d+'/modules.dep','w').write(''.join(f'{pre[part]}{fn[n]}:'+''.join(' '+where(part,x)+fn[x] for x in dep[n])+'\n' for n in sorted(sets[part])))
    # libmodprobe refuses a dependency that has no line of its own, also one of system_dlkm
    if part=='vendor_dlkm':
        need={x for n in sets[part] for x in dep[n] if x not in sets[part]}
        open(d+'/modules.dep','a').write(''.join(f'{where(part,n)}{fn[n]}:'+''.join(' '+where(part,x)+fn[x] for x in dep[n])+'\n' for n in sorted(need)))
    for k,v in J['load'].items():
        if k.startswith(part+'/'): open(d+'/'+k.split('/')[1],'w').write('\n'.join(v)+'\n')
out='out'; shutil.rmtree(out,ignore_errors=True); os.makedirs(out+'/vb'); meta('vb',out+'/vb')
UU={'vendor_dlkm':'19d713bc-aec6-5825-b851-75e68e99fc4e','system_dlkm':'637eebeb-5e1c-5e30-9ec0-bdd3b501fe7b'}
for p in UU:
    r=f'{W}/{p}'; os.makedirs(r+'/lib/modules'); os.makedirs(r+'/etc'); meta(p,r+'/lib/modules'); shutil.copy(p+'.prop',r+'/etc/build.prop')
    for f in('fs_config_dirs','fs_config_files'): open(r+'/etc/'+f,'w').close()
    for d,ds,fs in os.walk(r):
        for x,m in[(d,0o755)]+[(d+'/'+f,0o644) for f in fs]:
            os.chmod(x,m)
    # The labels come from a file, so that this also works without root. The last match counts.
    l='system_dlkm_file' if p[0]=='s' else 'vendor_file'; open(f'{W}/fc_{p}','w').write(f'(/.*)? u:object_r:{l}:s0\n'+('' if p[0]=='s' else '/etc(/.*)? u:object_r:vendor_configs_file:s0\n'))
    S.run(['mkfs.erofs','-zlz4hc,12',*(['-C16384'] if p[0]=='s' else []),'-T1230768000','-U',UU[p],'--all-root',f'--file-contexts={W}/fc_{p}',f'{out}/{p}.img',r],check=True,stdout=S.DEVNULL)
    x=f'{W}/x_{p}'; S.run(['fsck.erofs',f'--extract={x}',f'{out}/{p}.img'],check=True,stdout=S.DEVNULL); S.run(['diff','-r',r,x],check=True)
    # the partitions of the phone; the sideload zip cannot resize them
    assert os.path.getsize(f'{out}/{p}.img')<={'vendor_dlkm':34439168,'system_dlkm':3080192}[p],p
    print(p,'modul',len(sets[p]),'ukuran',os.path.getsize(f'{out}/{p}.img'),'isi cocok setelah dibaca ulang')
import mpsim
for p,q in(('vb',out+'/vb'),('vendor_dlkm',W+'/x_vendor_dlkm/lib/modules'),('system_dlkm',W+'/x_system_dlkm/lib/modules')):
    for l in glob.glob(q+'/modules.load*'):
        n,f,b=mpsim.sim(q+'/modules.dep',l); print('modprobe Android',p,os.path.basename(l),n-len(f),'dari',n); assert not f,(p,f,b)
for k,v in J['load'].items():
    p=k.split('/')[0]; miss=[x for x in v if x.replace('-','_').removesuffix('.ko') not in sets[p]]; assert not miss,(k,miss)
for p in sets:
    for n in sets[p]:
        for x in dep[n]: assert x in sets[p] or (p=='vendor_dlkm' and x in sets['system_dlkm']),(p,n,x)
img=[os.path.join(d,'Image') for d,_,f in os.walk(root) if 'Image' in f and '_kernel_aarch64' in d][0]; shutil.copy(img,out+'/Image'); b=open(img,'rb').read(); v=re.search(rb'Linux version (\S+)',b)[1].decode(); print('Image',img,v,len(b)); assert v==ver
print('vb modul',len(sets['vb']))
for f in('Image','vendor_dlkm.img','system_dlkm.img'): print(hashlib.sha256(open(f'{out}/{f}','rb').read()).hexdigest(),f)
