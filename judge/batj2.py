"""Price each waiting batter with the simulator, one season block at a time."""
import sys,pickle,time;sys.path.insert(0,'.');sys.dont_write_bytecode=True
import numpy as np,futures as F
from collections import defaultdict
t=time.time();ys=range(*map(int,sys.argv[1].split('-')));Q=[q for q in pickle.load(open('leap-results/fun/batj.pkl','rb')) if q['year'] in ys]
Ms=pickle.load(open('leap-results/futures-models.pkl','rb'));balls=pickle.load(open(F.CACHE,'rb'))['balls'];key=defaultdict(list)
for i,(a,b) in enumerate(zip(balls[:,1].astype(int),balls[:,2].astype(int))): key[a,b].append(i)
out=[]
for y in ys:
    L=Ms[y];mom=[];own=[]
    for i,q in enumerate(Q):
        if q['year']!=y: continue
        rows=key.get((int(q['id']),q['inn']))
        if not rows: continue
        b=balls[rows];ok=~np.isin(b[:,4],(F.WD,F.NB));hit=np.where((ok.cumsum()==q['leg'])&(b[:,16].cumsum()==q['score']))[0]
        if not len(hit): continue
        a=rows[0];day=F.day_view(L,balls,dict(inn=q['inn'],start=a,stop=a+hit[0]+1),balls[key[int(q['id']),0]] if q['inn'] else None)
        C=dict((p,c) for p,_,c in q['opts'])
        for p,_,c in q['opts']:
            two=[c,q['mate']] if q['strike'] else [q['mate'],c];f=[0,q['matef']] if q['strike'] else [q['matef'],0]
            mom.append(dict(q,bat=two,faced=f,order=[C[x] for x in q['rest'] if x!=p],day=day,seed=17*i));own.append((i,p))
    if not mom: continue
    ev,_,_=F.forecast(L,balls,mom,800,seed=11,watch=True)
    pr={o:ev[j,5] for j,o in enumerate(own)}
    ch=[j for j,x in enumerate(mom) if x['inn']==1];w=[F.forecast(L,balls,[mom[j] for j in ch],1000,seed=s)[1] for s in(10**6,2*10**6)]
    wp={own[j]:(1-w[0][a],1-w[1][a]) for a,j in enumerate(ch)}
    for i in sorted({o[0] for o in own}):
        q=Q[i];ids=[p for p,_,_ in q['opts']];P=np.array([v for _,v,_ in q['opts']])
        out.append(dict({k:q[k] for k in('id','year','inn','leg','score','lost','target','par','y','before','runs','wk','win','matef')},mate=(q['mate']['br'],q['mate']['bo']),k=ids.index(q['who']),P=P/P.sum(),price=np.array([pr[i,p] for p in ids]),win2=np.array([wp[i,p] for p in ids]) if q['inn'] else None))
    print(y,len(mom),'options',round(time.time()-t),'s',flush=True)
pickle.dump(out,open(f'leap-results/fun/batj-{sys.argv[1]}.pkl','wb'))
