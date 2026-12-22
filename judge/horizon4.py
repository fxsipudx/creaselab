"""The "Warnings" section of docs/research/horizon.md. Needs leap-results/fun/horizon.pkl (judge/horizon1.py).
Writes leap-results/fun/horizon4-preds.pkl; tee the output to horizon4.log. Test 2018-26, each year fitted on earlier
years from 2012, innings apart. Model = mean of logistic and small trees; 'noD2' is usable before the bowler is named."""
import pickle,numpy as np
from sklearn.linear_model import LogisticRegression as LR
from sklearn.ensemble import HistGradientBoostingClassifier as H
T=pickle.load(open('leap-results/fun/horizon.pkl','rb'));X,Y,I=T['X'],T['Y'],T['I'];N=len(X)
match,year,inn,over=I[:,0],I[:,1],I[:,2],I[:,3];te=year>=2018
col=lambda s:[T['cols'].index(c) for k,v in T['steps'].items() if k in s for c in v]
SETS=dict(A=col(['A']),noD2=col(['A','B','C','D','E','F']),all=col(list(T['steps'])))
EV=dict(w6=1,w12=2,r6=15,r12=25);P={}
for e,t in EV.items():
    y=(Y[:,T['ycols'].index(e)]>=t).astype(float)
    for m in['const','over_inn']+[s+v for s in SETS for v in('','_lr')]: P[e,m]=np.full(N,np.nan)
    for yr in range(2018,2027):
        for c in(0,1):
            tr=(year>=2012)&(year<yr)&(inn==c);s=(year==yr)&(inn==c);P[e,'const'][s]=y[tr].mean()
            for o in np.unique(over[s]): P[e,'over_inn'][s&(over==o)]=y[tr&(over==o)].mean()
            for nm,cl in SETS.items():
                mu,sd=X[tr][:,cl].mean(0),X[tr][:,cl].std(0);sd[sd<1e-9]=1;a,b=(X[tr][:,cl]-mu)/sd,(X[s][:,cl]-mu)/sd
                l=LR(C=.1,max_iter=5000).fit(a,y[tr]).predict_proba(b)[:,1]
                g=H(max_iter=120,learning_rate=.05,max_leaf_nodes=12,min_samples_leaf=100,early_stopping=False).fit(a,y[tr]).predict_proba(b)[:,1]
                P[e,nm+'_lr'][s]=l;P[e,nm][s]=(l+g)/2
    print('fitted',e,flush=True)
pickle.dump(P,open('leap-results/fun/horizon4-preds.pkl','wb'),4)

u,ix=np.unique(match[te],return_inverse=True);M=len(u);rng=np.random.default_rng(42)
C=np.array([np.bincount(rng.integers(0,M,M),minlength=M) for _ in range(4000)],float)
year,inn,over,Y=year[te],inn[te],over[te],Y[te];P={k:v[te] for k,v in P.items()};n=len(ix);al=np.ones(n,bool)
tot=lambda v:np.bincount(ix,v,minlength=M)
ci=lambda a,b:np.percentile((C@a)/(C@b),[2.5,97.5])
ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p))
def per(v,m):  # mean within match, then equally over matches; returns (value, match means, has)
    d=tot(m.astype(float));h=(d>0).astype(float);z=tot(v*m)/np.maximum(d,1);return z.sum()/h.sum(),z,h
def tenth(p,m,sign=1,frac=.1):  # weights of the top (sign=-1: bottom) frac of rows in m; ties shared
    q=sign*p[m];k=frac*len(q);t=np.sort(q)[::-1][int(np.ceil(k))-1];w=np.zeros(n);z=sign*p
    eq=m&(z==t);w[m&(z>t)]=1;w[eq]=(k-w.sum())/eq.sum();return w
def worried(p,y,m,sign=1):
    w=tenth(p,m,sign);k=w.sum();said,hap=w@p/k,w@y/k;lo,hi=ci(tot(w*(y-p)),tot(w))
    return said,hap,lo,hi,hap/y[m].mean()
def line(t,z): s,h,lo,hi,x=z;return '%s said %5.1f%% happened %5.1f%% gap %+5.1f [%+5.1f, %+5.1f]  %.2fx usual'%(t,100*s,100*h,100*(h-s),100*lo,100*hi,x)
def change(p,q,y,m): v,z,h=per(ll(p,y)-ll(q,y),m);lo,hi=ci(z,h);return v,lo,hi
def verdict(p,a,y,m):
    v,lo,hi=change(p,a,y,m);s,hp,*_=worried(p,y,m);g=100*(hp-s);ok=hi<0 and abs(g)<=5
    return '%s (change %+.5f [%+.5f, %+.5f], tenth gap %+.1f)'%('PASS' if ok else 'FAIL',v,lo,hi,g)
print('\ntest rows',n,'matches',M,'first innings rows',(inn==0).sum(),'chase rows',(inn==1).sum())
for e,t in EV.items():
    y=(Y[:,T['ycols'].index(e)]>=t).astype(float)
    print('\n=== %s>=%d  happens %.1f%% of over ends (first innings %.1f%%, chase %.1f%%)'%(e,t,100*y.mean(),100*y[inn==0].mean(),100*y[inn==1].mean()))
    for v,ver in(('noD2','(i) all steps without D2'),('all','(ii) all steps with D2')):
        for suf,kind in(('','average'),('_lr','logistic alone')):
            p,a=P[e,v+suf],P[e,'A'+suf];d,lo,hi=change(p,a,y,al)
            print(' %s, %s'%(ver,kind))
            print('  log loss: constant %.5f  A %.5f  all steps %.5f  change %+.5f [%+.5f, %+.5f]'%(per(ll(P[e,'const'],y),al)[0],per(ll(a,y),al)[0],per(ll(p,y),al)[0],d,lo,hi))
            print(line('  most worried tenth :',worried(p,y,al)));print(line('  least worried tenth:',worried(p,y,al,-1)))
            if suf: print('  rule:',verdict(p,a,y,al));continue
            print(line('  A, most worried    :',worried(a,y,al)))
            o=np.argsort(p,kind='stable');print('  fifths, said/happened %:','  '.join('%.1f/%.1f'%(100*p[b].mean(),100*y[b].mean()) for b in np.array_split(o,5)))
            print('  RULE all rows     :',verdict(p,a,y,al))
            print('  RULE first innings:',verdict(p,a,y,inn==0))
            print('  RULE chases       :',verdict(p,a,y,inn==1))
            print(line('  2024-26 worried    :',worried(p,y,year>=2024)))
    b=P[e,'over_inn'];print(' over number and innings only')
    print('  log loss %.5f'%per(ll(b,y),al)[0]);print(line('  most worried tenth :',worried(b,y,al)));print(line('  least worried tenth:',worried(b,y,al,-1)))
    for v in('noD2','all'):
        hi_,lo_=np.zeros(n),np.zeros(n)
        for c in(0,1):
            for o in np.unique(over):
                m=(inn==c)&(over==o);hi_+=tenth(P[e,v],m,1,.2);lo_+=tenth(P[e,v],m,-1,.2)
        r=lambda w:(100*(w@y)/w.sum(),*(100*ci(tot(w*y),tot(w))))
        d=(C@tot(hi_*y))/(C@tot(hi_))-(C@tot(lo_*y))/(C@tot(lo_))
        print('  within each over x innings, %s: top fifth happened %.1f%% [%.1f, %.1f] (said %.1f%%)  bottom fifth %.1f%% [%.1f, %.1f] (said %.1f%%)  difference %.1f [%.1f, %.1f]  top/usual %.2fx'%(
            v,*r(hi_),100*hi_@P[e,v]/hi_.sum(),*r(lo_),100*lo_@P[e,v]/lo_.sum(),r(hi_)[0]-r(lo_)[0],*(100*np.percentile(d,[2.5,97.5])),r(hi_)[0]/100/y.mean()))
