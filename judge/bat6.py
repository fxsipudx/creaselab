"""The rebuilt batting brain, judged. usage: bat6.py [exam]"""
import sys,pickle,time;sys.dont_write_bytecode=True
import numpy as np,numba as nb
from sklearn.ensemble import HistGradientBoostingRegressor as H
exam='exam' in sys.argv;t0=time.time();say=lambda *a:print('  [%ds]'%(time.time()-t0),*a,flush=True)
src=open('judge/bat5b.py').read()
# same odds model and helpers as part 5, all seasons in four groups
head=src[:src.index('# outcomes:')].replace("exam=len(sys.argv)>1 and sys.argv[1]=='exam'","").replace("folds=[(yr<2024,yr>=2024)] if exam else ","folds=").replace("test=yr>=2024 if exam else np.ones(len(A),bool)","test=yr>=2024 if exam else yr>=2015")
exec(head);say('odds')
p=P['flow'];n=len(A);rt=pickle.load(open('leap-results/fun/bat5-ratings.pkl','rb'));T,num=rt['T'],rt['num']
end=np.r_[np.where(np.diff(Z[:,0]*2+Z[:,2]))[0]+1,len(Z)];zy=Z[:,1].astype(int);fc=np.maximum(Z[:,7].astype(int),1);pz=np.where(Z[:,5]<36,0,np.where(Z[:,5]<90,1,2))
BK=np.array([1,3,6,11,21]);bk=np.searchsorted(BK,fc,side='right')-1;legit=Z[:,8]==0
own=np.zeros((n,3));Yr=np.zeros(n);Yo=np.zeros(n);mt=np.zeros((n,3));Ym=np.zeros(n);rest=np.zeros(n);strike=np.zeros(n,bool);win=np.zeros(n)
cell=np.zeros((3,5,2))
for h_ in range(3):
    for b_ in range(5): k=legit&(zy<2015)&(pz==h_)&(bk==b_);cell[h_,b_]=Z[k,9].mean(),Z[k,10].mean()
dr=Z[:,9]-cell[pz,bk,0];do=Z[:,10]-cell[pz,bk,1]
for i,a in enumerate(A):
    j=a['ball'];f=end[np.searchsorted(end,j,side='right')];z=Z[j:f];me=num[a['opts'][a['k']]];q=pz[j:f];his=(z[:,3]==me)&legit[j:f]
    t=np.where(his&(z[:,7]<=12))[0];own[i]=np.bincount(q[t],minlength=3);Yr[i]=dr[j+t].sum();Yo[i]=do[j+t].sum()
    c=np.cumsum(z[:,20]==0);w=np.r_[True,c[:-1]<12];t=np.where((z[:,3]!=me)&legit[j:f]&w&(np.cumsum(np.r_[0,(z[:-1,10]>0)&(z[:-1,3]!=me)])==0))[0];mt[i]=np.bincount(q[t],minlength=3);Ym[i]=(dr-5.5*do)[j+t].sum()
    tot_=z[-1,17]+z[-1,11];rest[i]=tot_-a['score'];strike[i]=z[0,3]==me;win[i]=a['inn']==1 and tot_>=a['target']
bef=np.array([a['r12']-5.5*a['w12'] for a in A],float);old_=np.array([a['r36']-5.5*a['w36'] for a in A],float)
av=e.mean(2);su=e-av[:,:,None]                       # option x (runs,outs) x phase
def edge(v): return v[hit]-np.add.reduceat(p.reshape(-1,*[1]*(v.ndim-1))*v,st)
def ev(v): return np.add.reduceat(p*v,st)
def resid(X,y,w=None,k=None):
    o=np.zeros(len(y));k=np.ones(len(y),bool) if k is None else k
    for tr,te in folds:
        kk=tr&k if w is None else tr&k&(w>0);o[te]=y[te]-H(max_iter=120,learning_rate=.06,max_leaf_nodes=10,min_samples_leaf=200,early_stopping=False).fit(X[kk],y[kk],sample_weight=None if w is None else w[kk]).predict(X[te])
    return o
N=own.sum(1);m1=np.maximum(N,1);X0=np.column_stack([S,G,ev(av[:,0]),ev(av[:,1])])
yR=resid(X0,Yr/m1,N)*N;yO=resid(X0,Yo/m1,N)*N;ea=edge(av);es=edge(su);say('own balls')
co={}
for y in range(2015,2027 if exam else 2024):
    k=yr<y;c=[]
    for t,yy in((0,yR),(1,yO)):
        a_=np.column_stack([ea[k,t]*N[k],(es[k,t]*own[k]).sum(1)]);c.append(np.linalg.solve(a_.T@a_+np.diag(0.02*np.diag(a_.T@a_)),a_.T@yy[k]))
    co[y]=np.array(c)
print('how much each rating counts, learned from earlier seasons (average, phase suit):');[print('  ',y,'runs %.2f %.2f  dismissals %.2f %.2f'%tuple(co[y].ravel())) for y in co]
OLD=np.array([[.47,.596,.992],[.757,.906,1.06]])
@nb.njit(parallel=True,cache=False)
def play(st,size,pos,eff,mate,matef,leg,on,yi,base,sims,luck):
    V=np.zeros(len(pos))
    for i in nb.prange(len(st)):
        s0,m=st[i],size[i];order=np.argsort(pos[s0:s0+m]);b0=base[yi[i]]
        for c in range(m):
            q=np.empty(m,nb.int64);q[0]=c;u=1
            for o in order:
                if o!=c: q[u]=o;u+=1
            total=0.
            for s in range(sims):
                x,y=-1,q[0];fx,fy=matef[i],0;nxt=1;str_=on[i]        # x mate, y new man; str_ true: y faces
                for ball in range(leg[i],120):
                    h=0 if ball<36 else 1 if ball<90 else 2;f=(fy if str_ else fx)+1;who=y if str_ else x
                    k=0 if f<3 else 1 if f<6 else 2 if f<11 else 3 if f<21 else 4
                    er,eo=(mate[i,0,h],mate[i,1,h]) if who<0 else (eff[s0+who,0,h],eff[s0+who,1,h])
                    total+=b0[h,k,0]+er
                    if str_: fy+=1
                    else: fx+=1
                    l=luck[(s*241+ball*2)%len(luck)];l2=luck[(s*241+ball*2+1)%len(luck)]
                    if l<max(.004,b0[h,k,1]+eo):
                        if nxt>=m: break
                        if str_: y=q[nxt];fy=0
                        else: x=q[nxt];fx=0
                        nxt+=1
                    elif l2<.42: str_=not str_
                    if ball%6==5: str_=not str_
            V[s0+c]=total/sims
    return V
years=sorted(co);yi=np.clip(yr-years[0],0,len(years)-1);mate=np.array([a['mate'] for a in A],float);matef=S[:,7].astype(np.int64);leg=S[:,1].astype(np.int64);luck=np.random.default_rng(7).random(3_000_017);nb.set_num_threads(5)
def price(kind):
    f=(lambda y,r:np.stack([co[y][t,0]*r[:,t].mean(1)[:,None]+co[y][t,1]*(r[:,t]-r[:,t].mean(1)[:,None]) for t in(0,1)],1)) if kind=='new' else (lambda y,r:r*OLD)
    eff=np.zeros_like(e,dtype=float);me=np.zeros_like(mate);base=np.zeros((len(years),3,5,2))
    for q,y in enumerate(years):
        k=(yi==q);kr=k[row];eff[kr]=f(y,e[kr].astype(float));me[k]=f(y,mate[k])
        g=legit&(zy<y)&(zy>=y-3);r=np.zeros((g.sum(),2))
        zz=zy[g];bb_=Z[g,3].astype(int);hh=pz[g]
        for y2 in np.unique(zz): kk=zz==y2;r[kk]=f(y,T[y2][:2].transpose(1,0,2).astype(float))[bb_[kk],:,hh[kk]]
        for h_ in range(3):
            for b_ in range(5): kk=(hh==h_)&(bk[g]==b_);base[q,h_,b_]=(Z[g][kk][:,9]).mean()-r[kk,0].mean(),(Z[g][kk][:,10]).mean()-r[kk,1].mean()
    return play(st,size,pos,eff,me,matef,leg,strike,yi,base,400,luck),eff
def slope(y,x,k):
    k=test&k;y,x=y[k],x[k];b=(x@y)/(x@x);s=np.bincount(match[k],x*(y-b*x));se=np.sqrt((s**2).sum())/(x@x);return '%+.2f [%+.2f, %+.2f]'%(b,b-1.96*se,b+1.96*se)
first=S[:,0]==0;chase=~first;allm=np.ones(n,bool);sub=(('all',allm),('IPL',lg=='ipl'),('no internationals',lg!='t20s_male'))
yN=yR-5.5*yO
M=mt.sum(1);yM=resid(X0,Ym/np.maximum(M,1),M)*M
for kind in('new','old'):
    V,eff=price(kind);say(kind,'played out');net=eff[:,0]-5.5*eff[:,1];en=edge(net);x=(own*en).sum(1);v=edge(V);XV=np.column_stack([S,G,ev(V)])
    r1=resid(XV,rest,k=first);w1=resid(XV,100*win,k=chase);XF=np.column_stack([S,ev(V)]);f1=resid(XF,bef);f2=resid(XF,old_)
    print(f'\n=== {kind} brain: {test.sum()} arrivals, promised-run spread {v[test].std():.2f}')
    for nm,k in sub: print('  %-17s A own balls %s | B runs to the end %s | chase win points per run %s'%(nm,slope(yN,x,k),slope(r1,v,k&first),slope(w1,v,k&chase)))
    print('  fake, first innings: 12 before',slope(f1,v,first),' 13-36 before',slope(f2,v,first),'| partner',slope(yM,(mt*en).sum(1),allm))
    for nm,k in(('overs 1-10',leg<60),('overs 11-19',leg>=60)): print('  B %-12s'%nm,slope(r1,v,k&first))
    top=np.maximum.reduceat(V,st);sr=np.array([np.sort(V[s:s+c])[-2] for s,c in zip(st,size)]);print('  best leads second by median %.2f runs, over 1 run %.0f%%; captains give up %.2f a wicket; they pick the best %.0f%%'%(np.median((top-sr)[test]),100*((top-sr)[test]>1).mean(),(top-V[hit])[test].mean(),100*((top-V[hit])[test]<1e-9).mean()))
    if kind=='new': pickle.dump(dict(V=V,P=p,net=net,co=co),open('leap-results/fun/bat6%s.pkl'%('x' if exam else ''),'wb'),4)
