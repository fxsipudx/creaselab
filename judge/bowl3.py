import json,numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor as H
R=[r for y in range(2010,2027) for r in json.load(open(f'leap-results/fun/opt/{y}.b20p.json'))];yr=np.array([r['year'] for r in R]);n=np.array([r['n'] for r in R]);u,ix=np.unique([r['id'] for r in R],return_inverse=True)
S=np.array([[r['inn'],r['n'],r['score'],r['lost'],r['target'],(r['target']-r['score'])/(20-r['n']) if r['target'] else 0,r['par'],r['score']/max(1,r['n'])] for r in R],float)
def base(y,m=None):
    p=np.zeros(len(y));m=np.ones(len(y),bool) if m is None else m
    for f in range(5):
        te=yr%5==f;p[te]=H(max_iter=120,learning_rate=.05,max_leaf_nodes=12,min_samples_leaf=100,early_stopping=False).fit(S[~te&m],y[~te&m]).predict(S[te])
    return y-p
P=[np.array(r['P']) for r in R];c=lambda f:np.array([(lambda v:v[r['k']]-p@v)(np.array(f(r),float)) for r,p in zip(R,P)])
price=lambda r:np.array(r['pr'])-5.5*np.array(r['pw'])
x=c(price);a=c(lambda r:r['pr']);b=c(lambda r:r['pw']);new=c(lambda r:np.array(r['used'])==0)
Y={k:base(np.array([r[k] for r in R],float)) for k in 'yrw'};pv=np.array([np.nan if r['prev'] is None else r['prev'] for r in R]);ok=np.isfinite(pv);pre=base(np.nan_to_num(pv),ok)
def fit(y,X,s):
    X=np.column_stack(X)[s];y=y[s];A=np.linalg.inv(X.T@X);be=A@X.T@y;e=(y-X@be)[:,None]*X;g=np.array([np.bincount(ix[s],e[:,j],minlength=len(u)) for j in range(X.shape[1])]);se=np.sqrt(np.diag(A@(g@g.T)@A));return '  '.join('%+.2f [%+.2f, %+.2f]'%(v,v-1.96*w,v+1.96*w) for v,w in zip(be,se))
al=np.ones(len(R),bool)
for nm,s in(('A overs 1-6',n<6),('B overs 7-20',n>=6),('all 20',al),('  over 1',n==0),('  overs 2-6',(n>0)&(n<6)),('  overs 7-15',(n>=6)&(n<15)),('  overs 16-20',n>=15),('  2010-17',yr<2018),('  2018-23',(yr>=2018)&(yr<2024)),('  2024-26',yr>=2024)):
    print('%-14s n=%5d slope %s | fake %s'%(nm,s.sum(),fit(Y['y'],[x],s),fit(pre,[x],s&ok) if (s&ok).sum()>500 else '-'))
print('\napart: bowler runs ~ (runs part, wicket part); wickets ~ (runs part, wicket part)')
for nm,s in(('1-6',n<6),('7-20',n>=6),('all',al)): print('%-5s runs: %s | wickets: %s'%(nm,fit(Y['r'],[a,b],s),fit(Y['w'],[a,b],s)))
print('with "has not bowled yet" beside it, all:',fit(Y['y'],[x,new],al))
inns=len({r['key'] for r in R});g=np.array([price(r)[r['k']]-price(r).min() for r in R]);t=np.array([p@price(r)-price(r).min() for r,p in zip(R,P)]);print('gives up a over: 1-6 %.2f, 7-20 %.2f (greedy, uses the best man first so not reachable)'%(g[n<6].mean(),g[n>=6].mean()))
