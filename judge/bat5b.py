"""Ideas 2 and 3: odds with and without flow, own balls, partner, fake check, old simulator prices."""
import sys,pickle;sys.dont_write_bytecode=True
import numpy as np
from scipy.optimize import minimize
from sklearn.ensemble import HistGradientBoostingRegressor as H
exam=len(sys.argv)>1 and sys.argv[1]=='exam'
D=pickle.load(open('leap-results/fun/bat5.pkl','rb'));A=D['arr'];Z=D['balls']
A=[a for a in A if exam or a['year']<2024];yr=np.array([a['year'] for a in A]);test=yr>=2024 if exam else np.ones(len(A),bool)
folds=[(yr<2024,yr>=2024)] if exam else [(yr%4!=f,yr%4==f) for f in range(4)]
ph=lambda leg:0 if leg<36 else 1 if leg<90 else 2
def sit(a):
    left=120-a['leg'];rr=6*(a['target']-a['score'])/left if a['target'] else 0
    return [a['inn'],a['leg'],a['score'],a['lost'],a['target'],rr,a['par'],a['matef'],a['mate'][0].mean(),a['mate'][1].mean()]
def flow(a):
    g=a['score']-a['par']*(a['leg']/120)**1.1
    return [a['r12'],a['w12'],a['r36'],a['w36'],g,a['mater'],a['outf'][0],a['outf'][1]]
S=np.array([sit(a) for a in A],float);G=np.array([flow(a) for a in A],float)
size=np.array([len(a['opts']) for a in A]);st=np.r_[0,np.cumsum(size)[:-1]];row=np.repeat(np.arange(len(A)),size);hit=st+np.array([a['k'] for a in A])
pos=np.concatenate([a['pos'] for a in A]);h=np.array([ph(a['leg']) for a in A]);e=np.concatenate([a['e'] for a in A])
rr=e[np.arange(len(e)),0,h[row]];ro=e[np.arange(len(e)),1,h[row]];net=rr-5.5*ro
rank=np.concatenate([np.argsort(np.argsort(a['pos'],kind='stable')) for a in A]);lo=np.minimum.reduceat(pos,st)[row];lost=S[row,3]
hp=np.eye(3)[h[row]]
base=np.column_stack([rank==0,rank==1,rank==2,np.minimum(rank,5),abs(pos-lost-2),pos-lo,(pos-lo)**2/10,net[:,None]*hp,rr[:,None]*hp,(rank==0)*(h[row]==2),np.minimum(rank,5)*(h[row]==2),np.maximum(0,7.5-pos)*(h[row]==0),pos*S[row,1]/60,rr*S[row,1]/60]).astype(float)
g=np.column_stack([G[:,:5],S[:,5]*(S[:,0]>0),S[:,0]]);g=(g-g.mean(0))/g.std(0);g=g[row]
att=np.column_stack([rank==0,np.minimum(rank,5),pos-lo,rr*10,ro*100]).astype(float)
full=np.column_stack([base]+[att[:,[i]]*g for i in range(5)])
def fit(x,tr):
    k=tr[row];x=x[k];n=size[tr];s=np.r_[0,np.cumsum(n)[:-1]];hh=s+np.array([A[i]['k'] for i in np.where(tr)[0]]);sd=x.std(0)+1e-9;x=x/sd
    def f(b):
        z=x@b;t=np.maximum.reduceat(z,s);ez=np.exp(z-np.repeat(t,n));q=np.add.reduceat(ez,s);p=ez/np.repeat(q,n)
        return -(z[hh]-t-np.log(q)).sum()+b@b,-(x[hh].sum(0)-x.T@p)+2*b
    return minimize(f,np.zeros(x.shape[1]),jac=True,method='L-BFGS-B').x/sd
def prob(x,b):
    z=x@b;t=np.maximum.reduceat(z,st);ez=np.exp(z-t[row]);return ez/np.add.reduceat(ez,st)[row]
P={}
for nm,x in (('plain',base),('flow',full)):
    P[nm]=np.zeros(len(row))
    for tr,te in folds: k=te[row];P[nm][k]=prob(x,fit(x,tr))[k]
    print(nm,'log loss %.4f  top pick %.1f%%'%(-np.log(P[nm][hit][test]).mean(),100*np.mean([P[nm][s:s+n].argmax()==i-s for s,n,i in zip(st[test],size[test],hit[test])])))
match=np.unique([a['id'] for a in A],return_inverse=True)[1];lg=np.array([a['lg'] for a in A])
def clus(v,w=None):
    s=np.bincount(match[test],v[test]);return '%+.4f [%+.4f, %+.4f]'%((m:=v[test].mean()),*(m+c*1.96*np.sqrt(np.sum((np.bincount(match[test],v[test]-m))**2))/test.sum() for c in(-1,1)))
print('IDEA 3 log loss change with flow',clus(-np.log(P['flow'][hit])+np.log(P['plain'][hit])))
pf=P['flow'];print('  honesty',[('%.1f said, %.1f happened'%(100*pf[k].mean(),100*np.isin(np.where(k)[0],hit).mean())) for a,b in((0,.02),(.02,.07),(.07,.2),(.2,.5),(.5,1)) if (k:=(pf>=a)&(pf<b)&test[row]).any()])
# outcomes: next 12 legal balls split into his, his partner's, extras; and his first 12 faced
n=len(A);own=np.zeros((n,3));ownr=np.zeros(n);owno=np.zeros(n);mate=np.zeros((n,3));team=np.zeros(n);bef=np.zeros(n);old=np.zeros(n);op=np.zeros((n,2));opp={}
end=np.r_[np.where(np.diff(Z[:,0]*2+Z[:,2]))[0]+1,len(Z)];num=pickle.load(open('leap-results/fun/bat5-ratings.pkl','rb'))['num']
fc=Z[:,7].astype(int);fb=np.clip(fc,1,30);pz=np.minimum(2,np.where(Z[:,5]<36,0,np.where(Z[:,5]<90,1,2))).astype(int);nz=Z[:,9]-5.5*Z[:,10];ok=(Z[:,8]==0)&(Z[:,1]<2024)
mu=np.zeros((31,3))
for i in range(1,31):
    for q in range(3): mu[i,q]=nz[ok&(fb==i)&(pz==q)].mean() if (ok&(fb==i)&(pz==q)).sum()>50 else np.nan
mu=np.where(np.isnan(mu),np.nanmean(mu),mu);res=nz-mu[fb,pz]
for i,a in enumerate(A):
    j=a['ball'];z=Z[j:end[np.searchsorted(end,j,side='right')]];me=num[a['opts'][a['k']]];r=res[j:j+len(z)];q=pz[j:j+len(z)]
    c=np.cumsum(z[:,20]==0);w=np.r_[True,c[:-1]<12];his=(z[:,3]==me)&(z[:,8]==0)
    t=np.where(his&(z[:,7]<=12))[0];own[i]=np.bincount(q[t],minlength=3);ownr[i]=z[t,9].sum();owno[i]=z[t,10].sum();op[i,0]=r[t].sum()
    t=np.where((z[:,3]!=me)&(z[:,8]==0)&w&(np.cumsum(np.r_[0,(z[:-1,10]>0)&(z[:-1,3]!=me)])==0))[0];mate[i]=np.bincount(q[t],minlength=3);op[i,1]=r[t].sum()
    team[i]=(z[w,11]-5.5*np.minimum(1,z[w,12])).sum();bef[i]=a['r12']-5.5*a['w12'];old[i]=a['r36']-5.5*a['w36']
en=e[:,0]-5.5*e[:,1]
def edge(p,v): return v[hit]-np.add.reduceat(p[:,None]*v,st)
def ev(p,v): return np.add.reduceat(p[:,None]*v,st)
def resid(X,y,w=None):
    o=np.zeros(len(y))
    for tr,te in folds:
        kk=tr if w is None else tr&(w>0);o[te]=y[te]-H(max_iter=120,learning_rate=.06,max_leaf_nodes=10,min_samples_leaf=200,early_stopping=False).fit(X[kk],y[kk],sample_weight=None if w is None else w[kk]).predict(X[te])
    return o
def slope(y,x,k=None,z=1.96):
    k=test if k is None else k&test;y,x=y[k],x[k];b=(x@y)/(x@x);s=np.bincount(match[k],x*(y-b*x));se=np.sqrt((s**2).sum())/(x@x);return '%+.2f [%+.2f, %+.2f] n=%d'%(b,b-z*se,b+z*se,k.sum())
ipl=lg=='ipl'
for nm in('plain','flow'):
    p=P[nm];E=edge(p,en);X=np.column_stack([S,ev(p,en)]+([G] if nm=='flow' else []));N=own.sum(1);M=mate.sum(1)
    x=(own*E).sum(1);yo=resid(X,op[:,0]/np.maximum(N,1),N)*N;xm=(mate*E).sum(1);ym=resid(X,op[:,1]/np.maximum(M,1),M)*M
    eh=E[np.arange(n),h];yt=resid(X,team)
    print(f'\n--- odds: {nm}   edge spread {eh.std():.3f} net runs a ball; he faced {N[test].mean():.1f}')
    print('IDEA 2 own first 12     ',slope(yo,x),'| IPL',slope(yo,x,ipl));print('  partner (should be 0) ',slope(ym,xm),'| IPL',slope(ym,xm,ipl))
    print('  team next 12, per 6 balls',slope(yt,6*eh),'| IPL',slope(yt,6*eh,ipl))
    Er=edge(p,e[:,0]);Eo=edge(p,e[:,1]);yr_=resid(X,ownr/np.maximum(N,1),N)*N;yo_=resid(X,owno/np.maximum(N,1),N)*N
    a=np.column_stack([(own*Er).sum(1),(own*Eo).sum(1)])[test]
    for lab,yy in(('runs',yr_[test]),('outs',yo_[test])):
        iv=np.linalg.inv(a.T@a);b=iv@a.T@yy;u=a*(yy-a@b)[:,None];s=np.column_stack([np.bincount(match[test],u[:,c]) for c in(0,1)]);se=np.sqrt(np.diag(iv@(s.T@s)@iv));c=0 if lab=='runs' else 1;print('  %s on %s rating %.2f [%.2f, %.2f]'%(lab,lab,b[c],b[c]-1.96*se[c],b[c]+1.96*se[c]))
    XS=np.column_stack([S,ev(p,en)])
    b0=resid(XS,bef);o0=resid(XS,old);print('IDEA 3 fake: 12 before ',slope(b0,6*eh),'| IPL',slope(b0,6*eh,ipl));print('       fake: 13-36 before',slope(o0,6*eh),'| IPL',slope(o0,6*eh,ipl))
if not exam:
    pickle.dump(dict(P=P,st=st,size=size,E=edge(P['flow'],en)),open('leap-results/fun/bat5-odds.pkl','wb'),4)
    ix={(a['id'],a['inn'],a['leg'],a['opts'][a['k']]):i for i,a in enumerate(A)};O=pickle.load(open('leap-results/fun/batj.pkl','rb'));full_={(o['id'],o['inn'],o['leg'],o['who']):[q[0] for q in o['opts']] for o in O}
    R=[r for f in('2012-2013','2013-2018','2018-2024') for r in pickle.load(open(f'leap-results/fun/batj-{f}.pkl','rb'))];at={}
    for o in O: at.setdefault((o['id'],o['inn'],o['leg']),[]).append(o)
    out={k:np.full(n,np.nan) for k in P};miss=0
    for r in R:
        c=[o for o in at.get((r['id'],r['inn'],r['leg']),[]) if o['score']==r['score'] and len(o['opts'])==len(r['price'])]
        if not c: miss+=1;continue
        o=c[0];i=ix.get((r['id'],r['inn'],r['leg'],o['who']))
        ids=[q[0] for q in o['opts']]
        if i is None or not set(A[i]['opts'])<=set(ids): miss+=1;continue
        v=np.array([r['price'][ids.index(q)] for q in A[i]['opts']])
        for k in P: q=P[k][st[i]:st[i]+size[i]];out[k][i]=v[A[i]['k']]-q@v
    print('\nPart 2 simulator prices, IPL; unmatched',miss)
    for k in P:
        w=~np.isnan(out[k]);x=np.where(w,out[k],0);X=np.column_stack([S]+([G] if k=='flow' else []));print(' ',k,'team next 12',slope(resid(X,team),x,w),'| fake',slope(resid(S,bef),x,w))
