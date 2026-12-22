"""The ladder and how far it reaches (docs/research/horizon.md): each cumulative step A..F, for runs, wicket and win,
fitted on 2012..year-1 and judged on 2018-26, each innings its own model, equal weight to each match, 95% interval over
whole matches. Trees beside as a check. Needs leap-results/fun/horizon.pkl; writes horizon2-preds.pkl beside it."""
import os,sys,pickle,time;os.environ.setdefault('OMP_NUM_THREADS','1');sys.dont_write_bytecode=True
import numpy as np
from sklearn.linear_model import Ridge,LogisticRegression
from sklearn.ensemble import HistGradientBoostingRegressor as HR,HistGradientBoostingClassifier as HC
t0=time.time();T=pickle.load(open('leap-results/fun/horizon.pkl','rb'));X,Y,I=T['X'],T['Y'],T['I']
col={c:i for i,c in enumerate(T['cols'])};ix={c:i for i,c in enumerate(T['ycols'])};mid,year,inn,over=I[:,0],I[:,1],I[:,2],I[:,3]
RUNS=['r1','r6','r12','r24','rest_r','rest_w'];YN=['w1','w6','w12','w24','win'];LAD=list(T['steps']);TEST=year>=2018
cols={s:[col[c] for t in LAD[:i+1] for c in T['steps'][t]] for i,s in enumerate(LAD)}
for s in('C','D2'): cols['A+'+s]=cols['A']+[col[c] for c in T['steps'][s]]
y={t:Y[:,ix[t]] for t in RUNS+YN}
for t in YN[:4]: y[t]=(y[t]>0).astype(float)
def fit(t,c,tree):
    out=np.full(len(X),np.nan);yy=y[t];Z=X[:,c]
    for yr in range(2018,2027):
        for k in(0,1):
            tr=(year>=2012)&(year<yr)&(inn==k)&~np.isnan(yy);te=(year==yr)&(inn==k)
            if tree:
                m=(HR if t in RUNS else HC)(max_iter=120,learning_rate=.05,max_leaf_nodes=12,min_samples_leaf=100,early_stopping=False);A,B=Z[tr],Z[te]
            else:
                m=Ridge(alpha=100) if t in RUNS else LogisticRegression(C=.1,max_iter=5000);mu,sd=Z[tr].mean(0),Z[tr].std(0);sd[sd<1e-9]=1;A,B=(Z[tr]-mu)/sd,(Z[te]-mu)/sd
            m.fit(A,yy[tr]);out[te]=m.predict(B) if t in RUNS else m.predict_proba(B)[:,1]
    return out
P={(t,s):fit(t,cols[s],False) for t in RUNS+YN for s in cols};print('linear fitted',round(time.time()-t0),'s',flush=True)
TREE=['r6','r12','r24','rest_r','w6','win']
for t in TREE:
    for s in('A','D2','F'): P[t,'tree:'+s]=fit(t,cols[s],True)
print('trees fitted',round(time.time()-t0),'s',flush=True)
pickle.dump(P,open('leap-results/fun/horizon2-preds.pkl','wb'),4)
def loss(t,p,k):
    a,p=y[t][k],p[k]
    if t in RUNS: return (a-p)**2
    p=np.clip(p,1e-12,1-1e-12);return -(a*np.log(p)+(1-a)*np.log(1-p))
def stats(t,names,rows):
    """match means of each step's loss (matches x steps), bootstrap counts, and root mean square error of the first."""
    k=rows&TEST&~np.isnan(y[t]);u,j=np.unique(mid[k],return_inverse=True);n=np.bincount(j);mean=lambda v:np.bincount(j,v)/n
    M=np.array([mean(loss(t,P[t,s],k)) for s in names]).T;rng=np.random.default_rng(2026)
    W=rng.multinomial(len(u),np.ones(len(u))/len(u),4000)/len(u)
    return M,W,np.sqrt(mean((y[t][k]-P[t,names[0]][k])**2).mean()),len(u),int(k.sum())
def cell(M,W,a,b,base):
    d=M[:,b]-M[:,a];lo,hi=np.percentile(W@d,[2.5,97.5]);return '%+.3g [%+.3g,%+.3g]%s %+.2f%%'%(d.mean(),lo,hi,'*' if hi<0 else ' ',100*d.mean()/base)
def table(title,targets,names,pairs,rows):
    S={t:stats(t,names,rows) for t in targets};print('\n## '+title);print('%-9s'%''+''.join('%-36s'%t for t in targets))
    print('%-9s'%'matches'+''.join('%-36s'%('%d (%d rows)'%S[t][3:]) for t in targets))
    print('%-9s'%'A loss'+''.join('%-36.5g'%S[t][0][:,0].mean() for t in targets))
    print('%-9s'%'A RMSE'+''.join('%-36.4g'%S[t][2] for t in targets))
    for lab,a,b in pairs: print('%-9s'%lab+''.join('%-36s'%cell(S[t][0],S[t][1],names.index(a),names.index(b),S[t][0][:,0].mean()) for t in targets))
STEP=[(s,p,s) for p,s in zip(LAD,LAD[1:])]+[('F vs A','A','F')];EXTRA=[('C on A','A','A+C'),('D2 on A','A','A+D2')]
SUB={'all rows':inn>=0,'first innings':inn==0,'chases':inn==1};every=LAD+['A+C','A+D2']
print('\nchange in loss (negative is better), [95% interval], * = interval below 0, then % of A loss. runs: squared error; w*, win: log loss (RMSE = root Brier)')
for n,rows in SUB.items():
    table('runs, '+n,RUNS,every,STEP+EXTRA,rows);table('wicket and win, '+n,YN,every,STEP+EXTRA,rows)
table('win, chases, overs_done 1-6',['win'],every,STEP+EXTRA,(inn==1)&(over<=6))
for n,rows in SUB.items(): table('rest_r without 2026, '+n,['rest_r'],every,STEP+EXTRA,rows&(year<2026))
TS=['tree:A','tree:D2','tree:F']
table('TREES, all rows',TREE,TS,[('A..D2','tree:A','tree:D2'),('E,F','tree:D2','tree:F'),('F vs A','tree:A','tree:F')],inn>=0)
table('linear, same three steps, for comparison, all rows',TREE,['A','D2','F'],[('A..D2','A','D2'),('E,F','D2','F'),('F vs A','A','F')],inn>=0)
print('\n## tree loss minus linear loss at the same step, all rows')
for s in('A','D2','F'):
    out=[]
    for t in TREE:
        M,W=stats(t,[s,'tree:'+s],inn>=0)[:2];out.append('%-36s'%cell(M,W,0,1,M[:,0].mean()))
    print('%-9s'%s+''.join(out))
print('\n## player part (full F prediction minus A prediction), plain row standard deviations, 2018-26')
for t in('r6','rest_r'):
    for n,rows in SUB.items():
        k=rows&TEST;d=np.std(P[t,'F'][k]-P[t,'A'][k]);s=np.std(y[t][k]);print('%-7s %-14s sd player part %.3f | sd actual %.3f | ratio %.3f | sd A prediction %.3f'%(t,n,d,s,d/s,np.std(P[t,'A'][k])))
print('\ndone',round(time.time()-t0),'s')
