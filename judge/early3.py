"""Part 8. Did things go better when captains did what the brain preferred?"""
import json,numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor as H
A=[r for y in range(2010,2027) for r in json.load(open(f'leap-results/fun/opt/{y}.p8.json'))]
def run(R,nm,cuts):
    yr=np.array([r['year'] for r in R]);n=np.array([r['n'] for r in R]);u,ix=np.unique([r['id'] for r in R],return_inverse=True)
    S=np.array([[r['inn'],r['n'],r['score'],r['lost'],r['target'],(r['target']-r['score'])/(20-r['n']) if r['target'] else 0,r['par'],r['score']/max(1,r['n'])] for r in R],float)
    def base(y,m):
        p=np.zeros(len(y))
        for f in range(5):
            te=yr%5==f;p[te]=H(max_iter=120,learning_rate=.05,max_leaf_nodes=12,min_samples_leaf=100,early_stopping=False).fit(S[~te&m],y[~te&m]).predict(S[te])
        return y-p
    c=lambda f:np.array([(lambda v,p:v[r['k']]-p@v)(np.array(f(r),float),np.array(r['P'])) for r in R]);al=np.ones(len(R),bool)
    x=c(lambda r:np.array(r['pr'])-5.5*np.array(r['pw']));new=c(lambda r:np.array(r['used'])==0)
    Y=base(np.array([r['r']-5.5*r['w'] for r in R],float),al);pv=np.array([np.nan if r['prev'] is None else r['prev'] for r in R]);ok=np.isfinite(pv);F=base(np.nan_to_num(pv),ok)
    def fit(y,X,s):
        X=np.column_stack(X)[s];y=y[s];a=np.linalg.inv(X.T@X);b=a@X.T@y;e=(y-X@b)[:,None]*X;g=np.array([np.bincount(ix[s],e[:,j],minlength=len(u)) for j in range(X.shape[1])]);se=np.sqrt(np.diag(a@(g@g.T)@a));return '  '.join('%+.2f [%+.2f, %+.2f]'%(v,v-1.96*w,v+1.96*w) for v,w in zip(b,se))
    print(nm)
    for k,s in cuts(yr,n): print('   %-10s n=%5d slope %s | over before %s'%(k,s.sum(),fit(Y,[x],s),fit(F,[x],s&ok) if (s&ok).sum()>400 else '-'))
    print('   with "not used yet" beside it:',fit(Y,[x,new],al))
early=lambda yr,n:[('ALL',yr>0),('to 2017',yr<2018),('2018-23',(yr>=2018)&(yr<2024)),('2024-26',yr>=2024),('over 1',n==0),('overs 2-6',n>0)]
late=lambda yr,n:early(yr,n)[:4]+[('7-15',n<15),('16-20',n>=15)]
run([r for r in A if r['league']=='ipl'],'IPL overs 1-6',early);run([r for r in A if r['league']=='bbl' and r['n']<6],'BBL overs 1-6',early);run([r for r in A if r['league']=='bbl' and r['n']>=6],'BBL overs 7-20',late)
