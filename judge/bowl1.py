import sys,json,pickle,time;sys.path.insert(0,'.');sys.dont_write_bytecode=True
import numpy as np,futures as F,batting_brain as bb,over_brain as ob
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from companion import ratings,curve
from cricket import load
from over_data import charge
from over_study import fit_choice
t0=time.time();L=sys.argv[1] if len(sys.argv)>1 else 'ipl';A=2012 if L=='bbl' else 2010;tag='.bbl' if L=='bbl' else '';M=load(f'{L}_json.zip');par=curve.par_clock(M);B=ratings.Balls();ys=range(A,2027)
with ThreadPoolExecutor(3) as ex: fits=dict(zip(ys,ex.map(lambda y:ratings.fit(B,f'{y}-01-01'),ys)))
del B;_,use=F.sources();rows=[];miss=0
for mid,m in M:
    i_=m['info'];day=i_['dates'][0];y=int(day[:4])
    if y<A or i_['outcome'].get('method') or len(m['innings'])<2 or m['innings'][1].get('target',{}).get('overs',20)!=20: continue
    r=fits[y];g=i_['registry']['people'];xi=bb.side_now(m);hb={};tg=None
    for k,inn in enumerate(m['innings'][:2]):
        fld=next(t for t in i_['teams'] if t!=inn['team']);sp=defaultdict(list);sc=lost=0;pair=[];bl=[];pn=None
        for o in inn['overs']:
            n=o['over'];who=g[o['deliveries'][0]['bowler']]
            if n>19: break
            for q in o['deliveries'][0].get('replacements',{}).get('match',[]): xi[q['team']].add(g[q['in']]);xi[q['team']].discard(g.get(q.get('out'),''))
            h=ratings.phase(n)
            for p in xi[fld]:
                if p not in hb: hb[p]=F.habit(use,p,day)
            pool=[p for p in sorted(xi[fld]) if (hb[p][1]>=6 or sp[p]) and len(sp[p])<4 and not(sp[p] and sp[p][-1]==n-1)]
            net=[0,0]
            for b in o['deliveries']:
                if g[b['bowler']]==who: c,cr=charge(b);net[0]+=c;net[1]+=cr
            tot=sum(b['runs']['total'] for b in o['deliveries']);wk=sum(v['kind'] not in('retired hurt','retired not out') for b in o['deliveries'] for v in b.get('wickets',[]))
            if who in pool and len(pool)>1:
                x=[]
                for p in pool:
                    a=F.chooser(n,len(sp[p]),bool(sp[p]) and sp[p][-1]==n-2,float(ob.look(r,'bowl_runs',p,h)-5.5*ob.look(r,'bowl_out',p,h)),hb[p][0][n],hb[p][1]);x.append(a+[a[0]*(h==0),a[0]*(h==2),a[6]*(h==0),a[6]*(h==2),a[1]*(h==0),a[3]*(h==0)])
                rows.append(dict(id=mid,year=y,inn=k,n=n,score=sc,lost=lost,target=tg or 0,par=par(day),pool=pool,k=pool.index(who),x=np.array(x),pair=list(pair),upto=len(bl),used=[len(sp[p]) for p in pool],y=net[0]-5.5*net[1],r=net[0],w=net[1],prev=pn,key=f'{mid}|{k}'))
            elif who not in pool: miss+=1
            for b in o['deliveries']:
                c,cr=charge(b);gone={v['player_out'] for v in b.get('wickets',[])};pair=[g[q] for q in(b['batter'],b['non_striker']) if q not in gone];bl.append(dict(over=n+1,bowler=g[b['bowler']],charged=c,credit=int(cr)))
                for q in b.get('replacements',{}).get('match',[]): xi[q['team']].add(g[q['in']]);xi[q['team']].discard(g.get(q.get('out'),''))
            sp[who].append(n);sc+=tot;lost+=wk;pn=net[0]-5.5*net[1]
        for q in rows[::-1]:
            if q['key']!=f'{mid}|{k}': break
            q['bl']=bl
        tg=sc+1
yr=np.array([q['year'] for q in rows])
def loo(y):
    k=np.where(yr!=y)[0];s=np.cumsum([0]+[len(rows[i]['pool']) for i in k[:-1]]);sc,be=fit_choice(np.vstack([rows[i]['x'] for i in k]).astype(float),s,s+np.array([rows[i]['k'] for i in k]))
    for i in np.where(yr==y)[0]: z=sc.transform(rows[i]['x'])@be;p=np.exp(z-z.max());rows[i]['P']=(p/p.sum()).tolist()
with ThreadPoolExecutor(3) as ex: list(ex.map(loo,ys))
print(len(rows),'choices; bowler not in pool',miss,round(time.time()-t0))
for h,nm in enumerate(('1-6','7-15','16-20')):
    q=[r for r in rows if ratings.phase(r['n'])==h];f=np.concatenate([r['P'] for r in q]);z=np.concatenate([np.arange(len(r['P']))==r['k'] for r in q])
    print('overs',nm,'said-happened',[(round(f[s].mean(),3),round(z[s].mean(),3)) for a,b in((0,.02),(.02,.05),(.05,.15),(.15,.4),(.4,1.01)) if (s:=(f>=a)&(f<b)).sum()>50])
for y in ys:
    q=[{k:v for k,v in r.items() if k not in('x','bl')} for r in rows if r['year']==y];json.dump(dict(rows=q,bl={r['key']:r['bl'] for r in rows if r['year']==y}),open(f'leap-results/fun/opt/{y}{tag}.b20.json','w'),default=float)
