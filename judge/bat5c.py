"""Idea 1: at his 10th ball, do intent and control say more than the runs so far?"""
import sys,pickle;sys.dont_write_bytecode=True
import numpy as np
from collections import defaultdict
from sklearn.ensemble import HistGradientBoostingRegressor as H
exam=len(sys.argv)>1 and sys.argv[1]=='exam'
D=pickle.load(open('leap-results/fun/bat5.pkl','rb'));Z=D['balls'];rt=pickle.load(open('leap-results/fun/bat5-ratings.pkl','rb'));T,num=rt['T'],rt['num'];ids=defaultdict(dict)
BIG={'SLOG_SHOT','PULL','SLOG_SWEEP','REVERSE_SWEEP','SWEEP_SHOT','RAMP','UPPER_CUT','HOOK','REVERSE_SCOOP','PADDLE_SWEEP'};DEF={'DEFENDED','LEFT_ALONE','PUSH','DAB'}
B=pickle.load(open('leap-results/ballfacts.pkl','rb'));inn=defaultdict(list)
for b in B: inn[(b['i'],b['k'],b['batid'])].append(b)
par={};S=[];X=[];Y=[];mid=[];yr=[]
state=defaultdict(lambda:[0,0,0]);team=defaultdict(list)
for b in B: team[(b['i'],b['k'])].append(b)
for (i,k),v in sorted(team.items()):
    v.sort(key=lambda b:(b['o'],b['j']));y=int(v[0]['d'][:4])
    if y>=2024 and not exam: continue
    sc=lost=leg=0;hist=defaultdict(list)
    tg=sum(b['r']+b['x'] for b in team.get((i,1-min(b['k'] for b in v)),[])) if 0 else 0
    fut=defaultdict(list)
    for b in v:
        if not b['wide']: fut[b['batid']].append(b)
    for b in v:
        sc+=b['r']+b['x'];lost+=b['out'];leg+=not b['wide'];p=b['batid']
        if b['wide']: continue
        hist[p].append(b);q=hist[p]
        if len(q)==10 and len(fut[p])>10 and p in num:
            r=T[y][:2,num[p]];n=fut[p][10:20];ov=b['o'];h=0 if ov<6 else 1 if ov<15 else 2
            run=sum(a['r'] for a in q);S.append([k,ov,sc,lost,leg,run,sum(a['r']>=4 for a in q),sum(a['r']==0 for a in q),sum(a['r'] for a in q[-5:]),r[0,h],r[1,h],r[0].mean(),r[1].mean(),y,b['l']=='ipl'])
            X.append([sum(a['shot'] in BIG for a in q),sum(a['shot'] in DEF for a in q),sum(a['ctrl']=='0' for a in q),sum(a['ctrl_p']*(a['ctrl']=='0') for a in q),sum(a['beaten'] for a in q),sum(a['edge'] for a in q),sum(a['shot'] in BIG for a in q[-5:]),sum(a['ctrl']=='0' for a in q[-5:])])
            Y.append([sum(a['r'] for a in n),sum(a['out'] for a in n),len(n)]);mid.append(i);yr.append(y)
S,X,Y,yr=np.array(S,float),np.array(X,float),np.array(Y,float),np.array(yr);m=np.unique(mid,return_inverse=True)[1];N=Y[:,2]
test=yr>=2024 if exam else np.ones(len(yr),bool);folds=[(yr<2024,yr>=2024)] if exam else [(yr%4!=f,yr%4==f) for f in range(4)]
print('moments',test.sum(),'innings in',len(set(m[test])),'matches; next balls',N[test].mean().round(1))
def pred(X,y):
    o=np.zeros((3,len(y)))
    for s in range(3):
        for tr,te in folds: o[s,te]=H(max_iter=90,learning_rate=.04,max_leaf_nodes=6,min_samples_leaf=120,l2_regularization=20,early_stopping=False,random_state=s).fit(X[tr],y[tr],sample_weight=N[tr]).predict(X[te])
    return o.mean(0)
def lin(X,y):
    o=np.zeros(len(y))
    for tr,te in folds:
        mu,sd=X[tr].mean(0),X[tr].std(0)+1e-9;a=np.c_[np.ones(tr.sum()),(X[tr]-mu)/sd];w=N[tr];b=np.linalg.solve(a.T@(a*w[:,None])+np.diag([0]+[200]*X.shape[1]),a.T@(w*y[tr]));o[te]=np.c_[np.ones(te.sum()),(X[te]-mu)/sd]@b
    return o
def ci(v,w):
    v,w,mm=v[test],w[test],m[test];b=(v*w).sum()/w.sum();s=np.bincount(mm,w*(v-b));se=np.sqrt((s**2).sum())/w.sum();return '%+.5f [%+.5f, %+.5f]'%(b,b-1.96*se,b+1.96*se)
for lab,y in(('net',(Y[:,0]-5.5*Y[:,1])/N),('runs',Y[:,0]/N),('outs',Y[:,1]/N)):
    a,b=pred(S,y),pred(np.c_[S,X],y);l=lin(X,y-a);c=a+l
    print('%-4s trees with facts v without'%lab,ci((y-b)**2-(y-a)**2,N),'| linear on top',ci((y-c)**2-(y-a)**2,N))
    if lab!='net':
        from numpy.linalg import solve
    r=y-a
    for nm,col in(('attacking shots',0),('defensive shots',1),('mis-hits',2)):
        x=X[:,col]-lin(S,X[:,col]);k=test;be=(N[k]*x[k]*r[k]).sum()/(N[k]*x[k]**2).sum();s=np.bincount(m[k],N[k]*x[k]*(r[k]-be*x[k]));se=np.sqrt((s**2).sum())/(N[k]*x[k]**2).sum();print('     each extra %-16s %+.4f a ball [%+.4f, %+.4f]'%(nm,be,be-1.96*se,be+1.96*se))
slow=(S[:,5]<=8)&test;c=X[:,2]
print('SLOW STARTERS (8 or fewer off 10):')
for nm,k in(('0-1 mis-hits',slow&(c<=1)),('2-3',slow&(c>=2)&(c<=3)),('4+',slow&(c>=4))): print('  %-13s n=%4d next balls: %.1f runs per 100, out %.1f%% a ball | start %.1f runs, rating %.3f'%(nm,k.sum(),100*Y[k,0].sum()/N[k].sum(),100*Y[k,1].sum()/N[k].sum(),S[k,5].mean(),S[k,11].mean()))
