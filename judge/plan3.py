import json,numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor as H
R=[r for y in range(2010,2027) for r in json.load(open(f'leap-results/fun/opt/{y}.planp.json'))]
for r in R: r['ok']=all(v is not None for v in r['miss'])
print(len(R),'choices; some option impossible to plan around:',sum(not r['ok'] for r in R));A=R;R=[r for r in R if r['ok']]
yr=np.array([r['year'] for r in R]);n=np.array([r['n'] for r in R]);u,ix=np.unique([r['id'] for r in R],return_inverse=True)
S=np.array([[r['inn'],r['n'],r['score'],r['lost'],r['target'],(r['target']-r['score'])/(20-r['n']) if r['target'] else 0,r['par'],r['score']/r['n']] for r in R],float)
def base(y,m):
    p=np.zeros(len(y))
    for f in range(5):
        te=yr%5==f;p[te]=H(max_iter=120,learning_rate=.05,max_leaf_nodes=12,min_samples_leaf=100,early_stopping=False).fit(S[~te&m],y[~te&m]).predict(S[te])
    return y-p
c=lambda f:np.array([(lambda v,p:v[r['k']]-p@v)(np.array(r[f],float),np.array(r['P'])) for r in R]);al=np.ones(len(R),bool)
x,nw=c('miss'),c('now');Y=base(np.array([r['rest'] for r in R]),al);N1=base(np.array([r['y'] for r in R],float),al);pv=np.array([np.nan if r['prev'] is None else r['prev'] for r in R]);ok=np.isfinite(pv);F=base(np.nan_to_num(pv),ok)
def fit(y,X,s):
    X=np.column_stack(X)[s];y=y[s];a=np.linalg.inv(X.T@X);b=a@X.T@y;e=(y-X@b)[:,None]*X;g=np.array([np.bincount(ix[s],e[:,j],minlength=len(u)) for j in range(X.shape[1])]);se=np.sqrt(np.diag(a@(g@g.T)@a));return '  '.join('%+.2f [%+.2f, %+.2f]'%(v,v-1.96*w,v+1.96*w) for v,w in zip(b,se))
for nm,s in(('all',al),('2010-23',yr<2024),('2024-26',yr>=2024),('overs 7-15',n<15),('overs 16-20',n>=15)): print('%-12s PLAN PRICE v rest %s | fake %s | this over v next over %s'%(nm,fit(Y,[x],s),fit(F,[x],s&ok),fit(N1,[nw],s)))
print('plan beside this-over price, on rest of innings:',fit(Y,[x,nw],al));print('spread: plan %.2f, this over %.2f; captains give up %.2f by plan'%(x.std(),nw.std(),np.mean([r['miss'][r['k']] for r in R])))
print('\nCHANCE OF EACH NEW MAN (given a new man bowled)')
Q=[r for r in A if r['used'][r['k']]==0 and sum(v==0 for v in r['used'])>1]
def ll(q,w):
    o=[]
    for r in q:
        i=[j for j,v in enumerate(r['used']) if v==0];v=np.array([w(r['info'][r['pool'][j]]) for j in i]);o.append(-np.log(v[i.index(r['k'])]/v.sum()))
    return np.array(o)
W={'equal':lambda a:1.}
for e in(.05,.15,.3): W[f'overs+{e}']=lambda a,e=e:a[1]+e;W[f'(overs+{e}) x habit']=lambda a,e=e:(a[1]+e)*a[2]
for nm,q in(('2010-23',[r for r in Q if r['year']<2024]),('2024-26',[r for r in Q if r['year']>=2024])): print(' ',nm,len(q),{k:round(ll(q,w).mean(),3) for k,w in W.items()})
print('\nWICKET %: said / happened')
for nm,g in(('2010-17',lambda y:y<2018),('2018-26',lambda y:y>=2018),('2024-26',lambda y:y>=2024)):
    for h,(a,b) in enumerate(((6,15),(15,20))):
        q=[r for r in A if g(r['year']) and a<=r['n']<b and r['rec'][r['k']]];s=np.array([r['wp'][r['k']] for r in q]);t=np.array([r['took'] for r in q],float);f=np.array_split(np.argsort(s),5);print('  %s overs %d-%d n=%d all %.1f/%.1f  fifths %s'%(nm,a+1,b,len(q),100*s.mean(),100*t.mean(),[(round(100*s[i].mean(),1),round(100*t[i].mean(),1)) for i in f]))
