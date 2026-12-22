"""Part 8. Does the charge for unused men, found on the IPL, hold in Big Bash overs 7-20?"""
import sys,json;sys.path.insert(0,'.');sys.dont_write_bytecode=True
import numpy as np
from companion import early
from cricket import load
from sklearn.ensemble import HistGradientBoostingRegressor as H
_,games=early.history();day={i:m['info']['dates'][0] for i,m in load('bbl_json.zip')}
R=[r for y in range(2012,2027) for r in json.load(open(f'leap-results/fun/opt/{y}.p8.json')) if r['league']=='bbl' and r['n']>=6]
yr=np.array([r['year'] for r in R]);n=np.array([r['n'] for r in R]);u,ix=np.unique([r['id'] for r in R],return_inverse=True)
S=np.array([[r['inn'],r['n'],r['score'],r['lost'],r['target'],(r['target']-r['score'])/(20-r['n']) if r['target'] else 0,r['par'],r['score']/r['n']] for r in R],float)
def base(y,ok):
    p=np.zeros(len(y))
    for f in range(5): te=yr%5==f;p[te]=H(max_iter=120,learning_rate=.05,max_leaf_nodes=12,min_samples_leaf=100,early_stopping=False).fit(S[~te&ok],y[~te&ok]).predict(S[te])
    return y-p
memo={}
def w(p,d):
    if (p,d) not in memo: g=early.before(games.get(p,[]),d,15);memo[p,d]=sum(g)/len(g) if g else 0
    return memo[p,d]
X=[]
for r in R:
    P=np.array(r['P']);f=np.array(r['used'])==0;a=np.array([w(p,day[r['id']])>=1.5 for p in r['pool']]);v=[np.array(r['pr'])-5.5*np.array(r['pw']),f&a,f&~a];X.append([float(q[r['k']])-P@q for q in v])
X=np.array(X);Y=base(np.array([r['r']-5.5*r['w'] for r in R],float),np.ones(len(R),bool))
pv=np.array([np.nan if r['prev'] is None else r['prev'] for r in R]);ok=np.isfinite(pv);F=base(np.nan_to_num(pv),ok)
def fit(y,X):
    a=np.linalg.inv(X.T@X);b=a@X.T@y;e=(y-X@b)[:,None]*X;g=np.array([np.bincount(ix,e[:,j],minlength=len(u)) for j in range(X.shape[1])]);se=np.sqrt(np.diag(a@(g@g.T)@a));return ['%+.3f [%+.3f, %+.3f]'%(v,v-1.96*s,v+1.96*s) for v,s in zip(b,se)]
print(dict(zip(('price','unused regular (page 0.24)','unused part-timer (page 0.73)'),fit(Y,X))))
new=np.array([r['used'][r['k']]==0 for r in R]);reg=np.array([w(r['pool'][r['k']],day[r['id']])>=1.5 for r in R]);print('chosen unused: regulars',int((new&reg).sum()),'part-timers',int((new&~reg).sum()))
c=(X[:,1]*.24+X[:,2]*.73);print('price with the charge added:',fit(Y,(X[:,0]+c)[:,None]),'without:',fit(Y,X[:,:1]))
z=ok.astype(float)[:,None];print('over before, 3 decimals:',fit(F*ok,X[:,:1]*z))
