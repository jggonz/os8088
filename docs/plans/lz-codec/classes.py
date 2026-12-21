import pickle, json
c=pickle.load(open('corpus.pk','rb')); R=pickle.load(open('results.pk','rb'))
S={u['key']:u for u in c['streams']}
def cls(u):
    k=u['caller']
    if k=='os88kz.py': return 'kernel image (KERNEL.SYS blocks, big+small)'
    if k=='os88mod.py': return 'kernel modules (.DRV on-demand)'
    if k=='os88drv.py': return 'drivers'
    if k=='os88pkg.py':
        if any('REGULUS' in f[1] for f in u['files']): return 'Regulus Run (package parts)'
        return 'packages (asm + C, incl. parts)'
    if k in ('rrgroup.py','rrtext.py'): return 'Regulus Run (module groups, text)'
    return 'data files (MOD, MIDI, fonts, docs, wallpaper, worlds)'
cols=['n','shipped','lz4','lz4l1','s1','s1l05','s1l1','lzt','s2','lzb']
T={}
for k,r in R.items():
    cl=cls(S[k]); t=T.setdefault(cl,{x:0 for x in cols+['cnt']})
    t['cnt']+=1
    for x in cols: t[x]+=r[x]
tot={x:sum(t[x] for t in T.values()) for x in cols+['cnt']}
T['TOTAL']=tot
print('%-52s %4s %9s %9s %9s %9s %9s %9s %9s %9s %9s %9s'%('class','#','raw','shipped','LZ4','LZ4 l1','LZSA1','S1 l.5','S1 l1','LZT','LZSA2','LZB'))
for cl,t in T.items():
    print('%-52s %4d %9d %9d %9d %9d %9d %9d %9d %9d %9d %9d'%(cl,t['cnt'],*[t[x] for x in cols]))
print()
for cl,t in T.items():
    print('%-52s'%cl, ' '.join('%s %.1f%%'%(x,100*t[x]/t['n']) for x in cols[2:]), ' | vs LZ4: '+' '.join('%s %+.1f%%'%(x,100*(t[x]-t['lz4'])/t['lz4']) for x in cols[3:]))
json.dump(T,open('classes.json','w'),indent=1)
