"""Part 10, test 3. Can we say which of the five a captain will bring on?"""
import sys,json,re,unicodedata;sys.path.insert(0,'.');sys.dont_write_bytecode=True
import numpy as np
from datetime import date,timedelta
from cricket import load
from companion import bench
R=json.load(open('leap-results/fun/impact-options.json'));M=load('ipl_json.zip');from companion.captain import espn;H=bench.History(M,bench.espn_names('leap-results/espn-impact',espn()))
def build(stale):
    X=[];miss=0
    for r in R:
        m=H.match[r['id']];d=(date.fromisoformat(r['day'])-timedelta(days=stale)).isoformat() if stale else r['day']
        view=H.before(d);ids=[view.find(o,H.sheet(m)) for o in r['options']];miss+=ids.count(None);X.append(bench.features(view,ids,H.first(m)==r['team'],H.eleven(m,r['team'])))
    return X,miss
mid=np.array([r['id'] for r in R]);yr=np.array([r['day'][:4] for r in R]);k=np.array([r['k'] for r in R]);rng=np.random.default_rng(10);fold=dict(zip(sorted(set(mid)),rng.permutation(len(set(mid)))%20));fo=np.array([fold[i] for i in mid])
def score(X,nm,groups):
    P=np.zeros((len(R),5))
    for tr,te in groups:
        par=bench.fit([X[i] for i in np.where(tr)[0]],k[tr])
        for i in np.where(te)[0]: P[i]=bench.chances(X[i],par)
    t=np.any([te for _,te in groups],0);d=-np.log(P[t,k[t]])-np.log(5);u,ix=np.unique(mid[t],return_inverse=True);s,c=np.bincount(ix,d),np.bincount(ix);bs=[(lambda j:s[j].sum()/c[j].sum())(rng.integers(0,len(u),len(u))) for _ in range(3000)]
    print('%-34s n=%d log loss %.3f, equal shares %.3f, gap %.3f [%.3f, %.3f]; first choice right %.0f%%, top two %.0f%%'%(nm,t.sum(),d.mean()+np.log(5),np.log(5),d.mean(),*np.percentile(bs,[2.5,97.5]),100*(P[t].argmax(1)==k[t]).mean(),100*np.mean([(p>p[j]).sum()<2 for p,j in zip(P[t],k[t])])))
    f=P[t].ravel();z=(np.arange(5)==k[t][:,None]).ravel();q=np.array_split(np.argsort(f),3);print('    thirds, said and happened:',[(round(f[j].mean(),3),round(z[j].mean(),3)) for j in q],' over 50%%: %.2f %.2f n=%d'%(f[f>.5].mean(),z[f>.5].mean(),(f>.5).sum()))
loo=[(fo!=g,fo==g) for g in range(20)]
X,miss=build(0);print(len(R),'choices; names not tied to a man:',miss,'of',5*len(R));score(X,'JUDGED, left-out matches',loo);score(X,'2025 predicts 2026',[(yr=='2025',yr=='2026')])
X2,_=build(30);score(X2,'same, data a month old',loo)
print('weights',dict(zip(bench.NAMES,np.round(bench.fit(X,k)[2],2))))
# seen afterwards: does it hold late in the match, and at the start of a season?
P=np.zeros((len(R),5));PS=P.copy()
for tr,te in loo:
    for A,Q in((X,P),(X2,PS)):
        par=bench.fit([A[i] for i in np.where(tr)[0]],k[tr])
        for i in np.where(te)[0]: Q[i]=bench.chances(A[i],par)
first=np.array([H.first(H.match[r['id']])==r['team'] for r in R]);inn=np.array([r['inn'] for r in R]);n=np.array([r['n'] for r in R]);day=np.array([r['day'] for r in R])
start={y:sorted(set(day[yr==y]))[13] for y in('2025','2026')};young=np.array([d<=start[y] for d,y in zip(day,yr)])
for nm,q,Q in(('bats first, swaps while batting',first&(inn==0),P),('bats first, at the break or later',first&(inn==1),P),('bowls first, swaps while bowling',~first&(inn==0),P),('bowls first, at the break or later',~first&(inn==1),P),('first two weeks, month-old data',young,PS)):
    j=np.arange(len(R))[q];print('%-36s n=%d first right %.0f%%, said %.2f, log loss %.2f'%(nm,q.sum(),100*(Q[j].argmax(1)==k[j]).mean(),Q[j].max(1).mean(),-np.log(Q[j,k[j]]).mean()))
