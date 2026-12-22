"""How long is what we know useful? One table: every over end, inputs by step, what came next.
Needs leap-results/futures.pkl and futures-models.pkl. Writes leap-results/fun/horizon.pkl."""
import sys,pickle,time;sys.path.insert(0,'.');sys.dont_write_bytecode=True
import numpy as np,futures as F
from companion import curve,ratings
from cricket import load
STEPS=dict(
 A=['chase','over','over2','powerplay','death','score_vs_par','lost','lost2','lost_late','par','need_rate','need_sq','need_wk','last_runs','last_wk','runs_left','runs_left2','short12','short24','curve'],
 B=['faced_lo','faced_hi','new_men','since','vacant'],
 C=['bat_runs','bat_out','bat_unknown'],
 D=['exp_runs','exp_out'],
 D2=['bowl_runs','bowl_out','bowl_unknown'],
 E=['rest_bat_runs','rest_bat_out','rest_bat_n','rest_bowl_runs','rest_bowl_out'],
 F=['today_runs','today_out','first_runs','first_out'])
def chance(w,m):
    """The live win curve, fitted on earlier years, for the side batting, as log odds."""
    p=curve.predict(w[2],(m['inn'],6*m['n'],m['score'],m['lost'],m['target'] or 0),m['par'],w[0],w[1]);p=min(max(p if not m['inn'] else 1-p,.002),.998);return float(np.log(p/(1-p)))
def table(D,models,spin,legal,win,years=range(2012,2027)):
    a=D['balls'];key=a[:,1]*2+a[:,2];edge=np.r_[0,np.where(np.diff(key))[0]+1,len(a)];end=np.repeat(edge[1:],np.diff(edge));L=np.cumsum(legal)
    res=np.zeros(len(a));wres=np.zeros(len(a))      # surprise of each ball, by a model from earlier seasons
    for y in years:
        k=a[:,0]==y;X=F.ball_inputs(a[k])@models[y]['coef'].T;p=np.exp(X-X.max(1,keepdims=True));p/=p.sum(1,keepdims=True)
        res[k]=a[k,16]-p@models[y]['v'];wres[k]=(a[k,4]==F.W)-p[:,F.W]
    R,WK=np.r_[0,np.cumsum(a[:,16])],np.r_[0,np.cumsum(a[:,4]==F.W)];CR,CW,CN=[np.r_[0,np.cumsum(v)] for v in(res,wres,np.ones(len(a)))]
    CS=np.r_[0,np.cumsum(res*spin)];CSN=np.r_[0,np.cumsum(spin)]
    first={int(a[s,1]):(s,e) for s,e in zip(edge[:-1],edge[1:]) if a[s,2]==0};X,Y,I=[],[],[]
    for m in D['moments']:
        y=m['year']
        if y not in years: continue
        i,s,e=m['stop'],m['start'],end[m['stop']-1];n=m['n'];h=0 if n<6 else 1 if n<15 else 2;c=m['inn'];mo=models[y]
        assert i<e and a[i,1]==int(m['id']) and a[i,2]==c and a[i,3]==n,m['id']
        need=(m['target']-m['score'])/(120-6*n)*6 if c else 0.;d=np.clip(need-m['par']/20,-8,15) if c else 0.
        bats=[b for b in m['bat'] if b];f=[z for b,z in zip(m['bat'],m['faced']) if b];lead=m['order'][:len(m['bat'])-len(bats)]
        now=bats+lead;f+=[0]*(2-len(f));avg=lambda v,q:float(np.mean([z[q][h] for z in v])) if v else F.NEW_BAT[q=='bo']
        pool=[(b,k,l) for b,k,l in m['bowl'] if k<4 and l!=n-1]
        if pool:
            z=np.array([F.chooser(n,k,k>0 and l==n-2,b['wr'][h]-5.5*b['wo'][h],b['hab'][n],b['tot']) for b,k,l in pool])@mo['pick'];q=np.exp(z-z.max());q/=q.sum();ex=[float(q@[b[w][h] for b,_,_ in pool]) for w in('wr','wo')]
        else: ex=[0.,0.]
        w=np.array([sum(np.exp(b['hab'][n+1:]))*(4-k)*min(b['tot'],40)/40+1e-6 if k<4 else 0 for b,k,_ in m['bowl']]) if m['bowl'] else np.zeros(0)
        rb=[float(w@[np.mean(b[v][h:]) for b,_,_ in m['bowl']]/w.sum()) if w.sum()>0 else 0. for v in('wr','wo')]
        rest=m['order'][len(lead):][:4];g=lambda q:float(np.dot([.4,.3,.2,.1][:len(rest)],[np.mean(b[q][h:]) for b in rest])) if rest else 0.
        t=lambda C,u,v,K: float((C[v]-C[u])/(v-u+K));fs=first.get(int(m['id'])) if c else None
        x=dict(chase=c,over=n/20,over2=(n/20)**2,powerplay=n<6,death=n>=15,score_vs_par=(m['score']-m['par']*(n/20)**1.1)/20*(1-c),lost=m['lost']/5,lost2=(m['lost']/5)**2,lost_late=m['lost']/5*n/20,par=(m['par']-165)/20,need_rate=d/4,need_sq=d*abs(d)/16,need_wk=d/4*m['lost']/5,last_runs=m['hist'][-1]/10,last_wk=m['wk'][-1],runs_left=(m['target']-m['score'])/100 if c else 0.,runs_left2=((m['target']-m['score'])/100)**2 if c else 0.,short12=max(0,12-(120-6*n))/12,short24=max(0,24-(120-6*n))/24,curve=chance(win[y],m),
          faced_lo=np.log1p(min(f)),faced_hi=np.log1p(max(f)),new_men=sum(v<6 for v in f),since=np.log1p(min(m['since'],60)),vacant=len(bats)<2,
          bat_runs=avg(now,'br'),bat_out=avg(now,'bo'),bat_unknown=sum(b['bnew'] for b in now),exp_runs=ex[0],exp_out=ex[1],bowl_runs=a[i,13],bowl_out=a[i,14],bowl_unknown=a[i,15],
          rest_bat_runs=g('br'),rest_bat_out=g('bo'),rest_bat_n=len(m['order'])/5,rest_bowl_runs=rb[0],rest_bowl_out=rb[1],
          today_runs=t(CR,s,i,60),today_out=t(CW,s,i,60),first_runs=t(CR,*fs,60) if fs else 0.,first_out=t(CW,*fs,60) if fs else 0.)
        X.append([float(x[k]) for v in STEPS.values() for k in v]);o=[]
        for b in(1,6,12,24,999):
            j=i+int(np.searchsorted(L[i:e],L[i-1]+b))+1;j=min(j,e)       # up to and including the b-th legal ball
            o+=[R[j]-R[i],WK[j]-WK[i]]
        nx=m['next'][:2];o+=[nx[0][0],nx[0][1],sum(z[0] for z in nx),sum(z[1] for z in nx),np.nan if m['win'] is None else (m['win'] if not c else 1-m['win'])]
        # surprises so far and still to come, by kind of bowling, for the pace and spin question
        o+=[CS[i]-CS[s],CSN[i]-CSN[s],CS[e]-CS[i],CSN[e]-CSN[i],CR[i]-CR[s],i-s,CR[e]-CR[i],e-i]
        Y.append(o);I.append((int(m['id']),y,c,n,m['score'],m['lost']))
    return dict(X=np.array(X),cols=[k for v in STEPS.values() for k in v],steps=STEPS,Y=np.array(Y,float),I=np.array(I),
      icols=['match','year','innings','overs_done','score','lost'],
      ycols=['r1','w1','r6','w6','r12','w12','r24','w24','rest_r','rest_w','over_r','over_w','two_r','two_w','win','spin_past','spin_past_n','spin_next','spin_next_n','all_past','all_past_n','all_next','all_next_n'])
def flags():
    """Spin or not, and legal or not, for each ball, in the same order as futures.build."""
    S=ratings.styles();D=[];ids=set()
    for mid,m in load('ipl_json.zip'):
        i=m['info'];y=int(i['dates'][0][:4])
        if y<2010 or i['outcome'].get('method') or len(m['innings'])<2 or m['innings'][1].get('target',{}).get('overs',20)!=20: continue
        g=i['registry']['people']
        for k,inn in enumerate(m['innings'][:2]):
            for o in inn['overs']:
                if o['over']>19: break
                for b in o['deliveries']: z=S.get(g[b['bowler']],(0,None))[1];D.append((int(mid),k,o['over'],z is not None and z>=2,not({'wides','noballs'}&set(b.get('extras',{})))))
    return np.array(D)
if __name__=='__main__':
    t0=time.time();D=pickle.load(open(F.CACHE,'rb'));D.pop('picks');mo=pickle.load(open('leap-results/futures-models.pkl','rb'));fl=flags();W={y:(a_,b_,c_) for y,a_,b_,c_ in curve.Seasons(load('ipl_json.zip')).years(2012,2027)};a=D['balls']
    assert len(fl)==len(a) and (fl[:,:3]==a[:,1:4]).all();T=table(D,mo,fl[:,3].astype(float),fl[:,4].astype(int),W);print(T['X'].shape,'nan',np.isnan(T['X']).sum(),round(time.time()-t0))
    # leak check: spoil every ball after the moment's own next-ball row and the inputs must not move
    rng=np.random.default_rng(0);bad=0;mm=[m for m in D['moments'] if m['year']>=2012]
    for j in rng.integers(0,len(mm),60):
        m=mm[j];i=m['stop'];b=a.copy();b[i+1:,4]=rng.integers(0,9,len(a)-i-1);b[i+1:,5:]=rng.normal(size=(len(a)-i-1,12));b[i,4]=5;b[i,16]=6;q=dict(m,next=[(0,0)],win=None)
        k=slice(max(0,i-700),i+300);off=k.start;sub=dict(balls=b[k],moments=[dict(q,start=m['start']-off,stop=i-off)]);z=table(sub,mo,fl[k,3].astype(float),fl[k,4].astype(int),W)
        bad+=not np.allclose(z['X'][0],T['X'][j],atol=1e-5)
    print('leak check: inputs that moved',bad,'of 60')
    Y=T['Y'];ix={c:i for i,c in enumerate(T['ycols'])};print('next over equals next 6 legal balls',(Y[:,ix['r6']]==Y[:,ix['over_r']]).mean().round(3),(Y[:,ix['w6']]==Y[:,ix['over_w']]).mean().round(3),'means',dict(zip(T['ycols'],np.nanmean(Y,0).round(3))))
    pickle.dump(T,open('leap-results/fun/horizon.pkl','wb'),4);print(round(time.time()-t0))
