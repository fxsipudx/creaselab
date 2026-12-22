"""Wicket warning: do the page's own words hold up? docs/research/warnings.md. `build` first makes the rows."""
import sys,pickle,time;sys.path.insert(0,'.');sys.dont_write_bytecode=True
import numpy as np
from companion import warn
t0=time.time();F='leap-results/fun/warn.pkl'
if 'build' in sys.argv: pickle.dump(warn.everything(),open(F,'wb'));print('built',round(time.time()-t0),'s')
R=pickle.load(open(F,'rb'));c=warn.NAMES.index;print(len(R),'over ends',len({r['id'] for r in R}),'matches')
score=np.array([n in('bbl','over','over2','powerplay','death','level','lost','lost_late','last_runs','last_out') for n in warn.NAMES],float);rng=np.random.default_rng(12)
def forward(I,use=None):
    """-1 lower, 0 usual, 1 higher, for 2018-26, each season from earlier ones."""
    w=np.zeros(len(I),int)
    for y in range(2018,2027):
        M=warn.fit([r for r in I if r['year']<y],use)
        for j,r in enumerate(I):
            if r['year']==y: g=warn.gap(M,r['league'],r['n'],np.array(r['x'])*(1 if use is None else use));w[j]=(g>M['high'])-(g<M['low'])
    return w
def show(nm,I,on,k):
    """Wickets after the word, against the same over's average in the same league and seasons."""
    y,n=np.array([r['y'] for r in I],float),np.array([r['n'] for r in I]);u,ix=np.unique([r['id'] for r in I],return_inverse=True);av=np.zeros(len(I))
    for o in range(1,19): s=k&(n==o);av[s]=y[s].mean()
    s=k&on;d,q=np.bincount(ix,(y-av)*s,len(u)),np.bincount(ix,s*1.,len(u));mem=np.unique(ix[k]);J=mem[rng.integers(0,len(mem),(4000,len(mem)))];lo,hi=np.percentile(d[J].sum(1)/q[J].sum(1),[2.5,97.5])
    print('  %-34s n=%5d (%2.0f%%) happened %.1f%%, usual %.1f%%, gap %+.1f [%+.1f, %+.1f], times %.2f'%(nm,s.sum(),100*s.sum()/k.sum(),100*y[s].mean(),100*av[s].mean(),100*(y-av)[s].mean(),100*lo,100*hi,y[s].mean()/av[s].mean()));return lo,hi,y[s].mean()/av[s].mean()
for inn in(0,1):
    I=[r for r in R if r['inn']==inn];w=forward(I);a=forward(I,score);yr=np.array([r['year'] for r in I]);lg=np.array([r['league'] for r in I]);new=np.array([r['new'] for r in I])
    for L in warn.LEAGUES:
        k=(yr>=2018)&(lg==L);print('\n%s, %s'%(L.upper(),'CHASES, shown beside' if inn else 'FIRST INNINGS, JUDGED'),len({r['id'] for r,q in zip(I,k) if q}),'matches')
        h=show('said higher',I,w==1,k);l=show('said lower',I,w==-1,k);show('said about usual',I,w==0,k);r=show('said higher, 2023-26',I,w==1,k&(yr>=2023))
        if not inn: print('  RULE',L,'PASS' if h[0]>0 and h[2]>=1.15 and l[1]<0 and r[0]>0 else 'FAIL')
        show('fan rule: new man in',I,new,k);show('higher, no new man',I,(w==1)&~new,k);show('usual or lower, new man in',I,(w<1)&new,k);show('scoreboard alone, higher',I,a==1,k);show('scoreboard alone, lower',I,a==-1,k)
print(round(time.time()-t0),'s')
