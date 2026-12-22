"""Part 10, test 1. When the eleven changes, do the runs change as promised?"""
import pickle,numpy as np
R=pickle.load(open('leap-results/fun/swap.pkl','rb'))['rows'];yr=np.array([r['year'] for r in R]);lg=np.array([r['lg'] for r in R])
_,a=np.unique([r['bat'] for r in R],return_inverse=True);_,b=np.unique([r['bowl'] for r in R],return_inverse=True)
def within(v,k):
    """Take out each side's own season average, batting and bowling."""
    v=v[k].astype(float).copy();x,y=a[k],b[k]
    for _ in range(200):
        for g in(x,y): c=np.bincount(g,minlength=g.max()+1);v-=(np.bincount(g,v,minlength=len(c))/np.maximum(c,1))[g]
    return v
Y,A,B=[np.array([r[q] for r in R],float) for q in('runs','va','vb')]
def fit(k,mult=(1,1),show=True):
    y=within(Y,k);X=np.column_stack([within(A*mult[0],k),within(B*mult[1],k)]);i=np.linalg.inv(X.T@X);be=i@X.T@y;e=(y-X@be)[:,None]*X;cl=a[k];g=np.array([np.bincount(cl,e[:,j]) for j in(0,1)])
    df=len(y)/(len(y)-len(np.unique(a[k]))-len(np.unique(b[k])));se=np.sqrt(np.diag(i@(g@g.T)@i)*df);return be,se,X.std(0),len(y)
old=yr<2018;be,se,_,n=fit(old);print('2012-17 multipliers: batting %.2f (se %.2f), bowling %.2f (se %.2f), n=%d'%(be[0],se[0],be[1],se[1],n))
for nm,k in(('2018-26 JUDGED',~old),('2018-22',~old&(yr<2023)),('2023-26',yr>=2023),('no internationals',~old&(lg!='t20s_male')),('IPL',~old&(lg=='ipl')),('BBL',~old&(lg=='bbl'))):
    v,s,sd,n=fit(k,be);print('%-18s n=%5d batting %.2f [%.2f, %.2f] spread %.1f | bowling %.2f [%.2f, %.2f] spread %.1f'%(nm,n,v[0],v[0]-1.96*s[0],v[0]+1.96*s[0],sd[0],v[1],v[1]-1.96*s[1],v[1]+1.96*s[1],sd[1]))
