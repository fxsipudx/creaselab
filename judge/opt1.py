"""Rare bowling and batting calls in every IPL match since 2008, with how they went."""
import json,pickle,sys,time;sys.path.insert(0,'.');sys.dont_write_bytecode=True
import numpy as np
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import batting_brain as bb, over_brain_2 as b2
from companion import captain,curve,lite,ratings
from cricket import load
from over_data import candidates,charge,stream
from over_study import fit_choice,softmax
T=time.time();say=lambda *a:print(round(time.time()-T),'s',*a,flush=True)
M=load('ipl_json.zip');D=dict(M);par=curve.par_clock(M);base=lite.load('ipl',2026);B=ratings.Balls();S=ratings.styles()
# season ratings from before each season, in the shape the page's brain reads
memo=b2.fold_states(pickle.loads(b2.CACHE.read_bytes()));b2.fold_states=lambda rows:memo
every={p:p for p in B.players};brains={}
def one(y): d,p=captain.brain(B,f'{y}-01-01',every);return y,d,p
with ThreadPoolExecutor(3) as ex:
    for y,d,p in ex.map(one,range(2008,2027)): brains[y]=(d,p)
say('season brains')
def usable(m): return len(m['innings'])>1 and not m['info']['outcome'].get('method') and m['innings'][1].get('target',{}).get('overs',20)==20
def win(m,st): return lite.first_win(dict(base,par=par(m['info']['dates'][0])),st)
def overs(m):
    """Win chance for the side batting first at every over end, with runs and wickets."""
    out={};tg=None
    for k,i in enumerate(m['innings'][:2]):
        sc=w=n=0;out[k,0]=(win(m,(k,0,0,0,tg)),0,0,0)
        for o in i['overs']:
            for b in o['deliveries']: sc+=b['runs']['total'];w+=sum(v['kind'] not in('retired hurt','retired not out') for v in b.get('wickets',[]));n+=not({'wides','noballs'}&set(b.get('extras',{})))
            out[k,o['over']+1]=(win(m,(k,min(120,n),sc,min(10,w),tg)),sc,w,n)
        tg=sc+1
    return out
W={i:overs(m) for i,m in M if usable(m)};say('win chances',len(W))
rows=list(stream(M));x=[r[3][:,:17] for r in rows];lab=np.array([r[4] for r in rows]);yr=np.array([r[0] for r in rows]);say('bowling choices',len(rows))
P=[None]*len(rows)
def loo(y):
    k=np.where(yr!=y)[0];s=np.cumsum([0]+[len(x[i]) for i in k[:-1]]);sc,be=fit_choice(np.vstack([x[i] for i in k]),s,s+lab[k]);return y,sc,be
with ThreadPoolExecutor(3) as ex:
    for y,sc,be in ex.map(loo,range(2008,2027)):
        for i in np.where(yr==y)[0]: P[i]=softmax(sc.transform(x[i])@be,np.array([0]))
say('leave-one-season-out chances')
flat=np.concatenate(P);hit=np.concatenate([np.arange(len(p))==l for p,l in zip(P,lab)]);print('honesty',[(f'{a}-{b}',round(float(flat[q].mean()),3),round(float(hit[q].mean()),3)) for a,b in((0,.02),(.02,.05),(.05,.1),(.1,.3),(.3,1)) if (q:=(flat>=a)&(flat<b)).any()])
bowl=[];allsw=[];INN={}
for r,p,l in zip(rows,P,lab):
    y,(mid,k,n)=r[0],r[1];m=D[mid]
    if mid not in W: continue
    a,b=W[mid].get((k,n)),W[mid].get((k,n+1))
    if a is None or b is None: continue
    sign=1 if k==1 else -1;sw=sign*(b[0]-a[0]);inn=m['innings'][k];o=inn['overs'][n];g=m['info']['registry']['people'];nm=o['deliveries'][0]['bowler'];bat=inn['team'];fld=next(t for t in m['info']['teams'] if t!=bat);out=m['info']['outcome'];wn=out.get('winner') or out.get('eliminator')
    row=dict(id=mid,date=m['info']['dates'][0],year=y,inn=k,over=n+1,team=fld,opp=bat,bowler=nm,p=float(p[l]),new=bool(l==len(p)-1),swing=float(sw),runs=b[1]-a[1],wk=b[2]-a[2],before=float(a[0] if k==1 else 1-a[0]),after=float(b[0] if k==1 else 1-b[0]),won=wn==fld,score=f'{a[1]}/{a[2]}',stage=m['info']['event'].get('stage',''))
    allsw.append((row['team'],mid,row['p'],row['new'],row['swing'],row['runs'],row['wk'],row['won']))
    if True:
        L=[];sc=w=0;tg=None if k==0 else W[mid][0,max(q for a_,q in W[mid] if a_==0)][1]+1
        for oo in ([] if (mid,k) in INN else inn['overs']):
            for d in oo['deliveries']:
                e=d.get('extras',{});c,cr=charge(d);gone={v['player_out'] for v in d.get('wickets',[])};L.append(dict(over=oo['over']+1,bowler=g[d['bowler']],pair=[g[q] for q in(d['batter'],d['non_striker']) if q not in gone],charged=c,credit=int(cr)))
        INN.setdefault((mid,k),L);row.update(who=g[nm],P=[float(q) for q in p],state=dict(innings=k,n=6*n,score=a[1],lost=a[2],target=tg),par=par(m['info']['dates'][0]))
        bowl.append(row)
say('rare bowling calls',len(bowl))
# batting: same moments as the batting brain, from 2008
hist=bb.positions();bat=[];ballrow=[]
for mid,m in M:
    if mid not in W: continue
    y=int(m['info']['dates'][0][:4]);d_,pl=brains[y];g=m['info']['registry']['people'];xi=bb.side_now(m);day=m['info']['dates'][0];tg=None
    for k,inn in enumerate(m['innings'][:2]):
        seen=[];sc=lost=leg=0;d=[(o['over'],b) for o in inn['overs'] for b in o['deliveries']];st=[];cur=None
        for j,(ov,b) in enumerate(d):
            for q in b.get('replacements',{}).get('match',[]): xi[q['team']].add(g[q['in']]);xi[q['team']].discard(g.get(q.get('out'),''))
            pr=[g[b['batter']],g[b['non_striker']]];new=[p for p in pr if p not in seen]
            if j and len(new)==1 and lost and leg<114:
                who=new[0];mate=[p for p in pr if p!=who][0];pool=sorted(p for p in xi[inn['team']] if p not in seen)
                if who in pool and len(pool)>1:
                    h=ratings.phase(ov);opts=[dict(p=p,pos=bb.usual(hist,p,day),hand=S.get(p,(0,None))[0],rr=0.,ro=0.) for p in pool]
                    st.append(dict(id=mid,year=y,date=day,inn=k,over=ov,legal=leg,lost=lost,h=h,who=who,mate=mate,mate_hand=S.get(mate,(0,None))[0],opts=opts,score=sc,j=j,team=inn['team']))
            seen+=new;sc+=b['runs']['total'];lost+=sum(v['kind']!='retired not out' for v in b.get('wickets',[]));leg+=not({'wides','noballs'}&set(b.get('extras',{})))
        for s in st:
            nm=[n for n,q in g.items() if q==s['who']][0];mn=[n for n,q in g.items() if q==s['mate']][0];sc=w=n=r=f=0;ended=False
            for j,(ov,b) in enumerate(d):
                if j==s['j']: a=win(m,(k,min(119,n),sc,min(9,w),tg));lft=(n,sc,w)
                sc+=b['runs']['total'];w+=sum(v['kind'] not in('retired hurt','retired not out') for v in b.get('wickets',[]));n+=not({'wides','noballs'}&set(b.get('extras',{})))
                if j>=s['j'] and b['batter']==nm: r+=b['runs']['batter'];f+='wides' not in b.get('extras',{})
                if j>=s['j'] and any(v['player_out']==nm for v in b.get('wickets',[])): ended=True;break
            z=win(m,(k,min(120,n),sc,min(10,w),tg));sg=1 if k==0 else -1;out=m['info']['outcome'];wn=out.get('winner') or out.get('eliminator')
            s.update(name=nm,mname=mn,r=r,f=f,out=ended,before=float(a if k==0 else 1-a),after=float(z if k==0 else 1-z),swing=float(sg*(z-a)),won=wn==inn['team'],opp=next(t for t in m['info']['teams'] if t!=inn['team']),target=tg,stage=m['info']['event'].get('stage',''),names={q:n for n,q in g.items()});bat.append(s)
        tg=sum(b['runs']['total'] for _,b in d)+1
say('batting moments',len(bat))
rt={y:ratings.fit(B,f'{y}-01-01') for y in range(2008,2027)}
import over_brain as ob
for s in bat:
    for o in s['opts']: o['rr']=float(ob.look(rt[s['year']],'bat_runs',o['p'],s['h']));o['ro']=float(ob.look(rt[s['year']],'bat_out',o['p'],s['h']))
def lb(y): return y,bb.choice_fit([s for s in bat if s['year']!=y],False)
with ThreadPoolExecutor(3) as ex:
    for y,be in ex.map(lb,range(2008,2027)):
        for s in bat:
            if s['year']==y: p=bb.choice_p(s,be,False);s['P']=[float(q) for q in p];s['p']=float(p[[o['p'] for o in s['opts']].index(s['who'])])
f=np.array([s['p'] for s in bat]);say('batting chances; rare',int((f<.05).sum()))
for s in bat:
    r=rt[s['year']];ps=[o['p'] for o in s['opts']]+[s['mate']]
    s['rate']={p:dict(h=S.get(p,(0,None))[0],pos=bb.usual(hist,p,s['date']),n=sum(q<s['date'] for q,_ in hist.get(p,())),r=[float(ob.look(r,'bat_runs',p,h)) for h in range(3)],o=[float(ob.look(r,'bat_out',p,h)) for h in range(3)]) for p in ps}

import os;os.makedirs('leap-results/fun/opt',exist_ok=True)
for s in bat: s['opts']=[o['p'] for o in s['opts']];s.pop('names')
for y in range(2008,2027):
    d,p=brains[y];ids={r['id'] for r in bowl if r['year']==y}
    json.dump(dict(brain=dict(d,players=p),bowl=[r for r in bowl if r['year']==y],inn={f'{a}|{b}':v for (a,b),v in INN.items() if a in ids},bat=[s for s in bat if s['year']==y]),open(f'leap-results/fun/opt/{y}.json','w'))
say('saved',len(bowl),len(bat))
