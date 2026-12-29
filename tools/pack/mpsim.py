# Android's libmodprobe rules (LoadWithAliases / InsmodWithDeps / ModuleExists): which listed modules cannot be loaded?
import sys,os
can=lambda p:os.path.basename(p).removesuffix('.ko').replace('-','_')
def sim(depf,loadf):
    D={}
    for l in open(depf):
        a,_,b=l.rstrip('\n').partition(':'); D[can(a)]=[a]+b.split()
    ok=set(); bad={}
    def load(m):
        m=can(m)
        if m in ok: return True
        if m not in D: bad.setdefault(m,'tidak punya baris di modules.dep'); return False
        for x in reversed(D[m][1:]):
            if not load(x): bad.setdefault(m,'dependensi '+can(x)); return False
        ok.add(m); return True
    L=[l.strip() for l in open(loadf) if l.strip() and l[0]!='#']; f=[can(m) for m in L if not load(m)]
    return len(L),f,bad
if __name__=='__main__':
    n,f,b=sim(*sys.argv[1:3]); print('dimuat',n-len(f),'dari',n,'gagal',f); [print('  ',k,v) for k,v in b.items()]
