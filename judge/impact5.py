"""Part 10 again. Names, simple or full, and honest numbers: 2025 predicts 2026."""
import sys;sys.path.insert(0,'.');sys.dont_write_bytecode=True;sys.argv=sys.argv[:1]
import io,contextlib,numpy as np
with contextlib.redirect_stdout(io.StringIO()): exec(open('judge/impact4.py').read())
w=u=0
for r in R:
    m=H.match[r['id']];g=m['info']['registry']['people'];v=H.before(r['day']);f=v.find(r['options'][r['k']],H.sheet(m))
    if f is None: u+=1
    elif f!=g[r['on']]: w+=1;print('WRONG MAN',r['id'],r['options'][r['k']],v.name[f])
seen=sum(H.match[r['id']]['info']['registry']['people'][r['on']] in H.before(r['day']).name for r in R)
print('men who came on: right',len(R)-u-w,'not known',u,'wrong',w,'; had played before',seen)
tr,te=np.where(yr=='2025')[0],np.where(yr=='2026')[0];SIMPLE=[0,1,3,4,7];FULL=list(range(10));day26=mid[te];out={}
def probs(cols,A,fit_on,rows): par=bench.fit([A[i][:,cols] for i in fit_on],k[fit_on]);return np.array([bench.chances(A[i][:,cols],par) for i in rows])
def soften(P,T): Q=np.maximum(P,1e-12)**(1/T);return Q/Q.sum(1,keepdims=True)
def loss(P,j): return -np.log(P[np.arange(len(j)),k[j]])
rng=np.random.default_rng(11)
def ci(d,ids,n=4000):
    x,ix=np.unique(ids,return_inverse=True);s,c=np.bincount(ix,d),np.bincount(ix);b=[(lambda q:s[q].sum()/c[q].sum())(rng.integers(0,len(x),len(x))) for _ in range(n)];return '%.3f [%.3f, %.3f]'%(d.mean(),*np.percentile(b,[2.5,97.5]))
for nm,cols in(('simple',SIMPLE),('full',FULL)):
    P=np.zeros((len(tr),5));f=fo[tr]
    for g_ in np.unique(f): P[f==g_]=probs(cols,X2,tr[f!=g_],tr[f==g_])
    T=min(np.arange(.6,4.01,.05),key=lambda t:loss(soften(P,t),tr).mean())
    for fresh,A in(('month old',X2),('fresh',X)):
        raw=probs(cols,A,tr,te);Q=soften(raw,T);out[nm,fresh]=Q;top=Q.argmax(1)==k[te]
        print('%-7s %-9s softening %.2f | log loss raw %.3f, softened %.3f | first right %d/%d | top man said %.1f%% (raw %.1f%%), happened %.1f%%, gap %s'%(nm,fresh,T,loss(raw,te).mean(),loss(Q,te).mean(),top.sum(),len(te),100*Q.max(1).mean(),100*raw.max(1).mean(),100*top.mean(),ci(Q.max(1)-top,day26)))
for fresh in('month old','fresh'): print('full minus simple,',fresh,ci(loss(out['full',fresh],te)-loss(out['simple',fresh],te),day26))
Q=out['simple','month old'];rank=np.argsort(np.argsort(-Q,1),1);print('simple, happened by place in our order:',[round(float((rank[np.arange(len(te)),k[te]]==i).mean()),2) for i in range(5)])
