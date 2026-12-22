"""Part 8. Overs 1-6: odds for each season from a model fitted without it."""
import sys,json,time;sys.path.insert(0,'.');sys.dont_write_bytecode=True
import numpy as np
from threadpoolctl import threadpool_limits
from companion import early
t0=time.time();threadpool_limits(1);D=early.everything();print('built',round(time.time()-t0))
rng=np.random.default_rng(8)
for lg,R in D.items():
    yr=np.array([r['year'] for r in R])
    for y in sorted(set(yr)):
        tr=[r for r in R if r['year']!=y];par=early.fit(tr)
        one=[dict(r,x=[v[:1] for v in r['x']]) for r in tr];hb=early.fit(one)
        for r in R:
            if r['year']==y: x=np.array(r['x']);r['P']=early.chances(x,*par).tolist();r['H']=early.chances(x[:,:1],*hb).tolist()
    d=np.array([-np.log(r['P'][r['k']])+np.log(r['H'][r['k']]) for r in R]);u,ix=np.unique([r['id'] for r in R],return_inverse=True);s=np.bincount(ix,d);c=np.bincount(ix)
    bs=[(lambda j:s[j].sum()/c[j].sum())(rng.integers(0,len(u),len(u))) for _ in range(2000)]
    print(lg,'log loss %.3f, habit alone %.3f, gap %.3f [%.3f, %.3f]'%(np.mean([-np.log(r['P'][r['k']]) for r in R]),np.mean([-np.log(r['H'][r['k']]) for r in R]),d.mean(),*np.percentile(bs,[2.5,97.5])))
    f=np.concatenate([r['P'] for r in R]);z=np.concatenate([np.arange(len(r['P']))==r['k'] for r in R]);o=np.concatenate([[r['n']]*len(r['P']) for r in R])
    for nm,q in(('all',o>=0),('over 1',o==0)): print('  ',nm,[(f'{int(a*100)}-{int(b*100)}%',int(s.sum()),round(float(f[s].mean()),3),round(float(z[s].mean()),3)) for a,b in((0,.02),(.02,.05),(.05,.15),(.15,.4),(.4,1.01)) if (s:=q&(f>=a)&(f<b)).sum()>=100])
    print('   chance on men with under 6 past overs %.3f, happened %.3f'%(np.mean([sum(p for p,t in zip(r['P'],r['total']) if t<6) for r in R]),np.mean([r['total'][r['k']]<6 for r in R])))
    for y in sorted(set(yr)): json.dump([{k:v for k,v in r.items() if k not in('x','H')} for r in R if r['year']==y],open(f'leap-results/fun/opt/{y}.{lg}.early.json','w'))
print('done',round(time.time()-t0))

# strictly forward: each season from a model fitted on earlier seasons only
for lg,R in D.items():
    yr=np.array([r['year'] for r in R]);a=[];b=[];f=[];z=[];m=[]
    for y in sorted(set(yr))[4:]:
        tr=[r for r in R if r['year']<y];par=early.fit(tr);hb=early.fit([dict(r,x=[v[:1] for v in r['x']]) for r in tr])
        for r in R:
            if r['year']==y: x=np.array(r['x']);p=early.chances(x,*par);q=early.chances(x[:,:1],*hb);a.append(-np.log(p[r['k']]));b.append(-np.log(q[r['k']]));f+=list(p);z+=list(np.arange(len(p))==r['k']);m.append((p.max(),p.argmax()==r['k']))
    f,z,m=np.array(f),np.array(z),np.array(m);print(lg,'FORWARD log loss %.3f, habit alone %.3f; top man said %.3f, happened %.3f'%(np.mean(a),np.mean(b),*m.mean(0)),[(int(s.sum()),round(float(f[s].mean()),3),round(float(z[s].mean()),3)) for lo,hi in((0,.02),(.02,.05),(.05,.15),(.15,.4),(.4,1.01)) if (s:=(f>=lo)&(f<hi)).sum()>=100])
