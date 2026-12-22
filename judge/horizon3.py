"""Has 'today' (step F) learned anything about today? Real F against another match's F, F without the
players, the first innings in the chase, pace against spin, and the size of F.
Rules: docs/research/horizon.md. Needs leap-results/fun/horizon.pkl."""
import sys,pickle;sys.path.insert(0,'.');sys.dont_write_bytecode=True
import numpy as np
from sklearn.linear_model import LogisticRegression
T=pickle.load(open('leap-results/fun/horizon.pkl','rb'));X,Y,I=T['X'],T['Y'],T['I'];S=T['steps']
C={c:i for i,c in enumerate(T['cols'])};O={c:i for i,c in enumerate(T['ycols'])};mid,yr,inn,ov,score,lost=I.T
A=[C[c] for c in S['A']];AE=[C[c] for k in('A','B','C','D','D2','E') for c in S[k]];Fc=[C[c] for c in S['F']]
RUNS,YES=['r6','r12','r24','rest_r'],['win','w6>0'];OUT=RUNS+YES;TEST=range(2018,2027);te=yr>=2018
y={k:Y[:,O[k]] for k in RUNS+['win']};y['w6>0']=(Y[:,O['w6']]>0).astype(float)
def ci(d,ids,n=4000):
    """mean over matches of the within-match mean, and a whole-match bootstrap interval"""
    k=~np.isnan(d);_,ix=np.unique(ids[k],return_inverse=True);m=np.bincount(ix,d[k])/np.bincount(ix);rng=np.random.default_rng(7)
    b=m[rng.integers(0,len(m),(n,len(m)))].mean(1);return m.mean(),*np.percentile(b,[2.5,97.5])
def fm(t): return '%+9.4f [%+.4f, %+.4f]%s'%(*t,' *' if t[2]<0 else ' (worse)' if t[1]>0 else '')
# borrowed F: same year, innings and overs done, another match, nearest on score/15 and wickets; ties at random
rng=np.random.default_rng(3);donor=np.zeros(len(X),int)
for key in sorted(set(zip(yr,inn,ov))):
    r=np.where((yr==key[0])&(inn==key[1])&(ov==key[2]))[0]
    d=((score[r,None]-score[None,r])/15)**2+(lost[r,None]-lost[None,r])**2.
    d[mid[r,None]==mid[None,r]]=np.inf;assert np.isfinite(d.min(1)).all()
    donor[r]=r[np.argmin(d+rng.random(d.shape)*1e-9,1)]
XB=X.copy();XB[:,Fc]=X[donor][:,Fc];assert (mid[donor]!=mid).all()
def run(cols,Xtr,Xtests,keep=None):
    """fit on Xtr from 2012..year-1, per innings; predict each table in Xtests. keep: columns whose own part is returned"""
    P=[{k:np.full(len(X),np.nan) for k in OUT} for _ in Xtests];part=np.full(len(X),np.nan)
    for yy in TEST:
        for c in(0,1):
            tr=(yr>=2012)&(yr<yy)&(inn==c);t=(yr==yy)&(inn==c);Z=Xtr[tr][:,cols];mu,sd=Z.mean(0),Z.std(0);sd[sd<1e-9]=1;Z=(Z-mu)/sd
            Zt=[(Q[t][:,cols]-mu)/sd for Q in Xtests]
            for k in OUT:
                v=y[k][tr];g=~np.isnan(v)
                if k in RUNS:
                    w=np.linalg.solve(Z.T@Z+100*np.eye(len(cols)),Z.T@(v-v.mean()))
                    for p,z in zip(P,Zt): p[k][t]=v.mean()+z@w
                    if keep and k=='rest_r': part[t]=Zt[0][:,[cols.index(j) for j in keep]]@w[[cols.index(j) for j in keep]]
                else:
                    f=LogisticRegression(C=.1,max_iter=5000).fit(Z[g],v[g])
                    for p,z in zip(P,Zt): p[k][t]=f.predict_proba(z)[:,1]
    return P,part
def loss(P,k):
    p=P[k];v=y[k]
    if k in RUNS: return (p-v)**2
    q=np.clip(p,1e-12,1-1e-12);return np.where(np.isnan(v),np.nan,-(v*np.log(q)+(1-v)*np.log(1-q)))
def show(title,P,Q,rows=te,keys=OUT):
    print(title)
    for k in keys: d=loss(P,k)-loss(Q,k);print('  %-7s %s'%(k,fm(ci(d[rows],mid[rows]))))
print('rows',len(X),'test rows 2018-26',te.sum(),'test matches',len(set(mid[te])),'| change in loss (first minus second); squared error for runs, log loss for win and w6>0; * interval below 0')
(real,bor),part=run(AE+Fc,X,[X,XB],keep=Fc);(base,),_=run(AE,X,[X]);(tb,),_=run(AE+Fc,XB,[XB])
print('level of loss, A..E:',' '.join('%s %.4f'%(k,ci(loss(base,k)[te],mid[te])[0]) for k in OUT))
g=donor[te];print('donor gap, test rows: mean |score| %.2f, mean |lost| %.3f, exact on both %.1f%%'%(np.abs(score[g]-score[te]).mean(),np.abs(lost[g]-lost[te]).mean(),100*((score[g]==score[te])&(lost[g]==lost[te])).mean()))
print('\n1. REAL');show(' A..E+F minus A..E',real,base)
print('\n2. BORROWED (same model, borrowed F in test rows)');show(' REAL minus BORROWED (primary placebo)',real,bor);show(' BORROWED minus A..E',bor,base)
print(' trained and tested on borrowed');show(' trained-borrowed minus A..E',tb,base);show(' REAL minus trained-borrowed',real,tb)
for c,n in((0,'first innings'),(1,'chase')): show(' by innings, %s: REAL minus BORROWED'%n,real,bor,te&(inn==c))
(ar,ab),_=run(A+Fc,X,[X,XB]);(a,),_=run(A,X,[X]);(atb,),_=run(A+Fc,XB,[XB])
print('\n3. SCOREBOARD ONLY');show(' A+F minus A',ar,a);show(' A+BORROWED F (same model) minus A',ab,a);show(' A+F minus A+BORROWED F',ar,ab);show(' A+F trained and tested on borrowed, minus A',atb,a)
(fi,),_=run(AE+[C['first_runs'],C['first_out']],X,[X])
print('\n4. CHASE ONLY: A..E+first_runs,first_out minus A..E')
for lo,hi in((1,6),(7,12),(13,18)): show(' overs done %d-%d'%(lo,hi),fi,base,te&(inn==1)&(ov>=lo)&(ov<=hi))
tot=(Y[:,O['all_past']]+Y[:,O['all_next']])/(Y[:,O['all_past_n']]+Y[:,O['all_next_n']])
first={}
for i in np.lexsort((ov,inn,mid)): first.setdefault((mid[i],inn[i]),i)
ms=[m for m,c in first if c==0 and (m,1) in first];i0=np.array([first[m,0] for m in ms]);i1=np.array([first[m,1] for m in ms])
def corr(u,v,n=4000):
    rng=np.random.default_rng(7);b=[np.corrcoef(u[q],v[q])[0,1] for q in rng.integers(0,len(u),(n,len(u)))]
    return '%+.3f [%+.3f, %+.3f] over %d matches'%(np.corrcoef(u,v)[0,1],*np.percentile(b,[2.5,97.5]),len(u))
def within(v,g):
    v=v.copy()
    for k in set(g): v[g==k]-=v[g==k].mean()
    return v
print(' correlation of first innings and chase surprise per ball; first rows at overs done',sorted(set(ov[i0])|set(ov[i1])))
for nm,k in(('2012-26',(yr[i0]>=2012)),('2018-26',(yr[i0]>=2018))):
    u,v,s=tot[i0][k],tot[i1][k],yr[i0][k];print('  %s %s'%(nm,corr(u,v)));print('  %s, season means removed (extra, not in the rules) %s'%(nm,corr(within(u,s),within(v,s))))
print('\n5. PACE OR SPIN, 2012-26: slopes of surprise per ball still to come on past surprise, sum/(n+30)')
sp,spn,sn,snn,ap,apn,an,ann=[Y[:,O[k]] for k in('spin_past','spin_past_n','spin_next','spin_next_n','all_past','all_past_n','all_next','all_next_n')]
past=np.c_[sp/(spn+30),(ap-sp)/(apn-spn+30)];nxt={'spin':(sn,snn),'pace':(an-sn,ann-snn)};um=np.unique(mid[yr>=2012]);mi=np.searchsorted(um,mid)
def slopes(rows,demean):
    """per match cross-products, so a bootstrap resample is a sum; one intercept per checkpoint"""
    out={}
    for kind,(s,n) in nxt.items():
        r=rows[n[rows]>0];w=n[r];Z=past[r];v=s[r]/w;g=ov[r]*(1 if not demean else 100000)+(yr[r]*10+inn[r] if demean else 0)
        Z=Z.copy();v=v.copy()
        for k in set(g):
            j=g==k;Z[j]-=np.average(Z[j],axis=0,weights=w[j]);v[j]-=np.average(v[j],weights=w[j])
        M=np.zeros((len(um),2,2));h=np.zeros((len(um),2));np.add.at(M,mi[r],w[:,None,None]*Z[:,:,None]*Z[:,None,:]);np.add.at(h,mi[r],(w*v)[:,None]*Z);out[kind]=(M,h,len(r))
    return out
def pace_spin(title,rows,demean=False):
    o=slopes(rows,demean);rng=np.random.default_rng(7);W=np.vstack([np.ones(len(um)),*[np.bincount(q,minlength=len(um)) for q in rng.integers(0,len(um),(4000,len(um)))]])
    B={k:np.linalg.solve(np.tensordot(W,M,1),(W@h)[:,:,None])[:,:,0] for k,(M,h,_) in o.items()}
    f=lambda v:'%+.3f [%+.3f, %+.3f]'%(v[0],*np.percentile(v[1:],[2.5,97.5]))
    print(' '+title)
    for k,own in(('spin',0),('pace',1)): print('   next %s (rows %d): on past spin %s | on past pace %s | own minus other %s'%(k,o[k][2],f(B[k][:,0]),f(B[k][:,1]),f(B[k][:,own]-B[k][:,1-own])))
    print('   own minus other, mean of the two: %s'%f((B['spin'][:,0]-B['spin'][:,1]+B['pace'][:,1]-B['pace'][:,0])/2))
for demean in(False,True):
    if demean: print(' extra, not in the rules: season x innings x checkpoint means removed')
    for o_ in(6,10,14): pace_spin('overs done %d'%o_,np.where((yr>=2012)&(ov==o_))[0],demean)
    pace_spin('pooled',np.where((yr>=2012)&np.isin(ov,(6,10,14)))[0],demean)
print('\n6. SIZE: one SD of the fitted F part of rest_r (runs from here to the end of the innings), REAL model, test rows')
for o_ in(6,10): print('  overs done %d: both innings %.2f, first %.2f, chase %.2f'%(o_,*[part[te&(ov==o_)&k].std() for k in(inn>=0,inn==0,inn==1)]))
