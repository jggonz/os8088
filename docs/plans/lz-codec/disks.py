import sys, pickle, math, json
c=pickle.load(open('corpus.pk','rb'))
R=pickle.load(open('results.pk','rb'))
S={u['key']:u for u in c['streams']}
missing=[k for k in S if k not in R]
print('streams',len(S),'with results',len(R),'missing',len(missing))
# scenarios: per stream, which column replaces it (by shipped fmt)
SC={
 'lz4 lam=1 (same format, encoder only)': {0:'lz4l1',1:'lzb'},
 'LZSA1 lam=0 for LZ4 files':   {0:'s1',1:'lzb'},
 'LZSA1 lam=0.5 for LZ4 files':   {0:'s1l05',1:'lzb'},
 'LZSA1 lam=1 for LZ4 files':   {0:'s1l1',1:'lzb'},
 'LZSA1 lam=1 + LZSA2 for LZB files': {0:'s1l1',1:'s2'},
 'LZSA2 everywhere':            {0:'s2',1:'s2'},
 'LZB everywhere':              {0:'lzb',1:'lzb'},
 'LZT (LZSA1+rep) lam=0 for LZ4 files': {0:'lzt',1:'lzb'},
}
base={0:'lz4',1:'lzb'}
def delta(k, col):
    r=R[k]; f=S[k]['fmt']
    return r[col]-r[base[f]]
out={}
for scn,m in SC.items():
    tot=0
    for k in R:
        tot+=delta(k,m[S[k]['fmt']])
    out[scn]={'bytes':tot}
# per disk clusters
fileof={}
for k,u in S.items():
    for f in u['files']:
        fileof.setdefault(f,[]).append(k)
for scn,m in SC.items():
    per={}
    for dname,d in c['disks'].items():
        csz=d['csz']; old=new=0
        for fn,sz in d['files']:
            ks=[k for k in fileof.get((dname,fn),[]) if k in R]
            dd=sum(delta(k,m[S[k]['fmt']]) for k in ks)
            old+=math.ceil(sz/csz); new+=math.ceil((sz+dd)/csz)
        per[dname]=(old,new,old-new,d['nclus'],d['free'])
    out[scn]['disks']=per
json.dump(out,open('disks.json','w'),indent=1)
for scn in SC:
    print('== %s: %+d bytes over the distinct shipped streams'%(scn,out[scn]['bytes']))
    print('   '+'  '.join('%s %+d'%(dn,-v[2]) for dn,v in out[scn]['disks'].items()))
