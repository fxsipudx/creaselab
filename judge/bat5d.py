"""Idea 4: phase suit, settling speed, and personal gain from coming in later. Traits from earlier seasons only."""
import sys,pickle,os,time;sys.dont_write_bytecode=True
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor as H
exam=len(sys.argv)>1 and sys.argv[1]=='exam'
D=pickle.load(open('leap-results/fun/bat5.pkl','rb'));Z=D['balls'].astype(float);T=pickle.load(open('leap-results/fun/bat5-ratings.pkl','rb'))['T']
Z=Z[(Z[:,8]==0)&(exam|(Z[:,1]<2024))];y=Z[:,1].astype(int);ph=np.where(Z[:,5]<36,0,np.where(Z[:,5]<90,1,2));bat=Z[:,3].astype(int);bow=Z[:,4].astype(int);m=Z[:,0].astype(int)
rb=np.zeros((len(Z),3));rw=np.zeros(len(Z))
for q in np.unique(y): k=y==q;t=T[q];rb[k]=(t[0]-5.5*t[1])[bat[k]];rw[k]=(t[2]-5.5*t[3])[bow[k],ph[k]]
av=rb.mean(1);sp=rb[np.arange(len(Z)),ph]-av;net=Z[:,9]-5.5*Z[:,10]
rq=np.where(Z[:,18]>0,6*(Z[:,18]-Z[:,17])/np.maximum(1,120-Z[:,5]),0)
X=np.column_stack([Z[:,2],Z[:,5],np.minimum(Z[:,7],40),Z[:,16],Z[:,17],np.minimum(rq,30),Z[:,19]]);left=net-av-rw;res=np.zeros(len(Z))
for f in range(4):
    te=y%4==f;tr=np.where(~te)[0];tr=np.random.default_rng(f).choice(tr,min(len(tr),700000),False)
    res[te]=left[te]-H(max_iter=120,learning_rate=.08,max_leaf_nodes=16,min_samples_leaf=1500,early_stopping=False).fit(X[tr],left[tr]).predict(X[te])
NP=bat.max()+1;early=Z[:,7]<=10;set_=np.where(early,.5,-.5);entry=Z[:,13]/6;lateall=[]
test=(y>=2024) if exam else (y>=2015);s2=res.var()
def learn(q,x):
    """earlier seasons only: each man's slope on x beside his own average, shrunk by the spread seen so far"""
    k=y<q;b=bat[k];xx=x[k];r=res[k];n=np.bincount(b,minlength=NP).astype(float);sx=np.bincount(b,xx,NP);mx=sx/np.maximum(n,1);c=xx-mx[b]
    sxx=np.bincount(b,c*c,NP);sxy=np.bincount(b,c*r,NP);g=sxx>0;pop=sxy.sum()/sxx.sum();big=sxx>np.quantile(sxx[g],.8)
    d=sxy[big]/sxx[big]-pop;w=sxx[big];tau=max(1e-9,(w*(d**2-1.3*s2/w)).sum()/w.sum());t=np.zeros(NP);t[g]=(sxy[g]-pop*sxx[g])/(sxx[g]+s2/tau);return t,mx,np.sqrt(tau)
def report(nm,x,k,extra=None):
    k=k&test&(x!=0);A=np.column_stack([x[k]]+([] if extra is None else [extra[k]]));r=res[k];iv=np.linalg.inv(A.T@A);b=iv@A.T@r;u=A*(r-A@b)[:,None];s=np.column_stack([np.bincount(m[k],u[:,c]) for c in range(A.shape[1])]);se=np.sqrt(np.diag(iv@(s.T@s)@iv))
    print('  %-34s %+.2f [%+.2f, %+.2f] (98.3%%)  spread %.4f a ball, n=%d'%(nm,b[0],b[0]-2.394*se[0],b[0]+2.394*se[0],x[k].std(),k.sum()))
O=pickle.load(open('leap-results/fun/bat5-odds.pkl','rb')) if os.path.exists('leap-results/fun/bat5-odds.pkl') else None
ai=Z[:,15].astype(int);came=ai>=0;arr=D['arr'];top=np.zeros(len(arr),bool)
for i,a in enumerate(arr): top[i]=a['pos'].argmin()==a['k']
if O is not None:
    P=O['P']['flow']
    for i,(s,n) in enumerate(zip(O['st'],O['size'])): top[i]=P[s:s+n].argmax()==arr[i]['k']
plan=came&top[np.maximum(ai,0)];every=np.ones(len(Z),bool)
groups=(('all balls',every),('came in at a wicket',came),('planned arrivals only',plan))
print('average rating check (left over, should be 0):');report('average',av-av.mean(),every)
print('(a) SPECIALLY SUITED TO A PHASE');[report(n,sp,k,av-av.mean()) for n,k in groups];[report('  '+n,sp,ph==i,av-av.mean()) for i,n in enumerate(('powerplay','middle','death'))]
st=np.zeros(len(Z));en=np.zeros(len(Z));sd=[]
for q in np.unique(y[test]):
    k=y==q;t,mx,a=learn(q,set_);st[k]=t[bat[k]]*(set_[k]-mx[bat[k]]);t2,mx2,b=learn(q,np.where(came,entry,0));en[k]=np.where(came[k],t2[bat[k]]*(entry[k]-mx2[bat[k]]),0);sd.append((q,round(a,3),round(b,4)))
print('real spread between men found (settling, per over later):',sd)
print('(b) QUICK OR SLOW TO SETTLE');[report(n,st,k) for n,k in groups];report('first 10 balls only',st,early)
print('(c) COMING IN LATER');[report(n,en,k) for n,k in groups[1:]]
# --- tougher check: is settling just average quality, phase suit or past over-performance in disguise?
def multi(nm,cols,k):
    k=k&test;A=np.column_stack([c[k] for c in cols]);A=A-A.mean(0);r=res[k]-res[k].mean();iv=np.linalg.inv(A.T@A);b=iv@A.T@r;u=A*(r-A@b)[:,None];s=np.column_stack([np.bincount(m[k],u[:,c]) for c in range(A.shape[1])]);se=np.sqrt(np.diag(iv@(s.T@s)@iv))
    print('  %-34s '%nm+'  '.join('%+.2f [%+.2f, %+.2f]'%(x,x-2.394*z,x+2.394*z) for x,z in zip(b,se)))
past=np.zeros(len(Z));tr8=np.zeros(len(Z));nb=np.zeros(len(Z))
for q in np.unique(y[test]):
    k=y==q;o=y<q;n=np.bincount(bat[o],minlength=NP);past[k]=(np.bincount(bat[o],res[o],NP)/(n+300))[bat[k]];tr8[k]=learn(q,set_)[0][bat[k]];nb[k]=n[bat[k]]
print('TOUGH settling: trait x early | average | phase suit | past level | trait itself')
inter=tr8*set_
for n,k in groups: multi(n,(inter,av,sp,past,tr8),k)
multi('men with 500+ past balls',(inter,av,sp,past,tr8),nb>=500)
multi('IPL-size check: first innings',(inter,av,sp,past,tr8),Z[:,2]==0);multi('chases',(inter,av,sp,past,tr8),Z[:,2]==1)
print('AVERAGE RATING by balls faced (leftover; 1+ this = how much counts)')
for a,b in((1,5),(6,12),(13,25),(26,200)): multi(f'balls {a}-{b}',(av,),(Z[:,7]>=a)&(Z[:,7]<=b)&came)
q=max(y);f=lambda v:'%+.3f'%v
np.save('leap-results/fun/settle.npy',learn(q+1,set_)[0])
