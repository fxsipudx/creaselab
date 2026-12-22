import sys,pickle,numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor as H
R=[r for f in sys.argv[1:] for r in pickle.load(open(f'leap-results/fun/batj-{f}.pkl','rb'))]
def go(R,name):
    yr=np.array([r['year'] for r in R]);u,ix=np.unique([r['id'] for r in R],return_inverse=True)
    S=np.array([[r['inn'],r['leg'],r['score'],r['lost'],r['target'] or 0,6*(r['target']-r['score'])/(120-r['leg']) if r['target'] else 0,r['par'],r['score']/r['leg'],r['matef'],np.mean(r['mate'][0]),np.mean(r['mate'][1])] for r in R],float)
    def base(y):
        p=np.zeros(len(y))
        for f in range(3):
            te=(yr%3==f);p[te]=H(max_iter=80,learning_rate=.05,max_leaf_nodes=8,min_samples_leaf=80,early_stopping=False).fit(S[~te],y[~te]).predict(S[te])
        return y-p
    c=lambda r,v:v[r['k']]-r['P']@v
    def iv(y,x,z):
        b=(z@y)/(z@x);e=np.bincount(ix,z*(y-b*x));se=np.sqrt((e**2).sum())/abs(z@x);return '%+.2f [%+.2f, %+.2f]'%(b,b-1.96*se,b+1.96*se)
    x=np.array([c(r,r['price']) for r in R]);Y=lambda k:base(np.array([r[k] for r in R],float))
    print(f'\n{name}: {len(R)} wickets, {len(u)} matches, edge spread {x.std():.2f} runs')
    print('  PRIMARY next 12 balls  ',iv(Y('y'),x,x));print('  fake check, 12 before  ',iv(Y('before'),x,x));print('  runs only              ',iv(Y('runs'),x,x),' wickets',iv(Y('wk'),x,x))
    g=np.array([r['price'].max()-r['price'][r['k']] for r in R]);s=np.array([np.sort(r['price'])[-1]-np.sort(r['price'])[-2] for r in R]);print('  captain gives up %.2f runs per wicket (12-ball view); best beats second by median %.2f'%(g.mean(),np.median(s)))
    q=np.argsort(x);n=len(q)//5;y=Y('y');print('  fifths (promised, delivered)',[(round(x[q[i*n:(i+1)*n]].mean(),2),round(y[q[i*n:(i+1)*n]].mean(),2)) for i in range(5)])
    k=[i for i,r in enumerate(R) if r['inn'] and r['win'] is not None]
    if k and name.startswith('all'):
        A=[R[i] for i in k];a=np.array([c(r,r['win2'][:,0]) for r in A]);b=np.array([c(r,r['win2'][:,1]) for r in A]);ix0=ix;ix=ix[k];yr=yr[k];S=S[k];w=base(np.array([1-r['win'] for r in A],float))
        print('  CHASES won ~ win chance',iv(w,a,b),'|',iv(w,b,a),' real spread %.1f points'%(100*np.sqrt(max(0,np.mean(a*b)))),len(A))
        W=[r['win2'].mean(1) for r in A];print('  captain gives up %.1f win points per chase wicket (includes noise)'%(100*np.mean([v.max()-v[r['k']] for v,r in zip(W,A)])))
go(R,'all')
for n,f in(('first innings',lambda r:not r['inn']),('chase',lambda r:r['inn']),('overs 1-10',lambda r:r['leg']<60),('overs 11-20',lambda r:r['leg']>=60)): go([r for r in R if f(r)],n)
