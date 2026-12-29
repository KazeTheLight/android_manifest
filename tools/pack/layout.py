# lay the 7.3 build out like the 6.18 dist, so the same test and pack tools read it
import json,os,shutil,sys
W=os.path.expanduser('~/klee-work/'); T=W+'t/'; J=json.load(open(T+'pack/lists.json')); path=J['path']; sets=J['sets']; A=T+'art/'
shutil.rmtree(A,ignore_errors=True)
n=lambda f:os.path.basename(f)[:-3].replace('-','_')
ko={}
for r in ('o','m','md','mv'):      # later ones win, except zram/zsmalloc which stay the GKI ones
    for d,_,fs in os.walk(W+r):
        for f in fs:
            if f.endswith('.ko'):
                k=n(f)
                if k in ko and r=='m' : continue      # GKI modules come from the kernel build
                if k in ko and ko[k][0]==r: print('ganda',k,ko[k][1],d)
                ko[k]=(r,d+'/'+f)
need=set().union(*map(set,sets.values()))|{'page_pool','crc_ccitt','libarc4','gnss','netfs'}
bi={x.strip()[:-3].split('/')[-1].replace('-','_') for x in open(W+'o/modules.builtin')}
miss=sorted(x for x in need if x not in ko)
print('dibutuhkan',len(need),'ada',len(need)-len(miss)); print('bawaan kernel:',[x for x in miss if x in bi]); print('TIDAK ADA:',[x for x in miss if x not in bi])
from collections import Counter
print(Counter(ko[x][0] for x in need if x in ko))
for x in need:
    if x in ko and x in path: os.makedirs(A+os.path.dirname(path[x]),exist_ok=True); shutil.copy(ko[x][1],A+path[x])
K=A+'src/out/dist/kernel_device_modules-6.18/mgk_64_k66_kernel_aarch64.user/'; os.makedirs(K,exist_ok=True)
shutil.copy(W+'o/arch/arm64/boot/Image',K); shutil.copy(W+'o/vmlinux.symvers',K)
