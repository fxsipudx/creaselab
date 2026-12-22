import json,numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor as H
R=[r for y in range(2010,2027) for r in json.load(open(f'leap-results/fun/opt/{y}.judge.json'))]
yr=np.array([r['year'] for r in R]);u,ix=np.unique([r['id'] for r in R],return_inverse=True);rg=np.random.default_rng(42)
S=np.array([[r['inn'],r['over'],r['score'],r['lost'],r['target'],(r['target']-r['score'])/(21-r['over']) if r['target'] else 0,r['par'],r['score']/(r['over']-1)] for r in R],float)
def base(y):
    p=np.zeros(len(y))
    for f in range(5):
        te=(yr%5)==f;p[te]=H(max_iter=120,learning_rate=.05,max_leaf_nodes=12,min_samples_leaf=100,early_stopping=False).fit(S[~te],y[~te]).predict(S[te])
    return y-p
PR=[np.array(r['P'])/sum(r['P']) for r in R]
def tr(k): return np.array([(lambda v:v[r['k']]-p@v)(np.array(r[k],float)) for r,p in zip(R,PR)])
Y1,Y2=base(np.array([r['y1'] for r in R],float)),base(np.array([r['y2'] for r in R],float))
T={k:tr(k) for k in('price','raw','plan','used','fig')};W=[np.bincount(rg.integers(0,len(u),len(u)),minlength=len(u))[ix].astype(float) for _ in range(500)]
def slope(y,ks,sel=None):
    sel=np.ones(len(y),bool) if sel is None else sel;X=np.column_stack([T[k] for k in ks])[sel];yy=y[sel]
    f=lambda w:np.linalg.solve((X*w[:,None]).T@X,(X*w[:,None]).T@yy)
    b=f(np.ones(len(yy)));z=np.array([f(w[sel]) for w in W]);return ' '.join('%s %+.2f [%+.2f, %+.2f]'%(k,a,*np.quantile(z[:,j],[.025,.975])) for j,(k,a) in enumerate(zip(ks,b)))
print(len(R),'choices',len(u),'matches; spread of edge: price %.2f plan %.2f'%(T['price'].std(),T['plan'].std()))
print('PRIMARY next over ~ price   ',slope(Y1,['price']));print('raw ratings, no fitted weights',slope(Y1,['raw']));print('+ figures today and quota    ',slope(Y1,['price','fig','used']))
for n,s in(('2010-17 (outside weights fit)',yr<2018),('2018-23',(yr>=2018)&(yr<2024)),('2024-26',yr>=2024),('overs 7-15',S[:,1]<16),('overs 16-20',S[:,1]>=16),('first innings',S[:,0]==0),('chase',S[:,0]==1)): print('  %-30s'%n,slope(Y1,['price'],s))
print('PLANNING rest ~ plan        ',slope(Y2,['plan']));print('rest ~ next-over price       ',slope(Y2,['price']));print('rest ~ both                  ',slope(Y2,['plan','price']))
A=lambda k:np.array([r[k][r['k']]-min(r[k]) for r in R]);inns=len({(r['id'],r['inn']) for r in R})
print('captain gives up, as promised: price %.2f/over, plan %.2f/over; per innings %.1f, %.1f'%(A('price').mean(),A('plan').mean(),A('price').sum()/inns,A('plan').sum()/inns))
q=np.argsort(T['price']);n=len(q)//5;print('fifths (promised, delivered):',[(round(T['price'][q[i*n:(i+1)*n]].mean(),2),round(Y1[q[i*n:(i+1)*n]].mean(),2)) for i in range(5)])
z=[]
for _ in range(40):
    t=np.array([(lambda v:v[np.searchsorted(p.cumsum(),rg.random()*.999999)]-p@v)(np.array(r['price'],float)) for r,p in zip(R,PR)]);z.append((t@Y1)/(t@t))
print('fake captains drawn from the odds: slope %.2f, sd %.2f'%(np.mean(z),np.std(z)))
# how separable are the options? chance the top pick is truly ahead needs rating error; show gaps
g=np.array([np.sort(r['price'])[1]-np.sort(r['price'])[0] for r in R]);print('gap best to second: median %.2f runs, over 1 run %.0f%%'%(np.median(g),100*(g>1).mean()))
