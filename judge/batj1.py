"""Every wicket: what was known, who could come in, and what happened next."""
import sys,json,pickle,time;sys.path.insert(0,'.');sys.dont_write_bytecode=True
import numpy as np,futures as F
from concurrent.futures import ThreadPoolExecutor
from companion import ratings,curve
import batting_brain as bb,over_brain as ob
from cricket import load
from collections import defaultdict
t0=time.time();M=dict(load('ipl_json.zip'));par=curve.par_clock(list(M.items()));B=ratings.Balls();ys=range(2012,2027)
with ThreadPoolExecutor(3) as ex: fits=dict(zip(ys,ex.map(lambda y:ratings.fit(B,f'{y}-01-01'),ys)))
del B;pos,use=F.sources();out=[];drop=0
def card(r,p,day):
    k=r['players'].get(p);a,b=(r['bat_balls'][k],r['bowl_balls'][k]) if k is not None else (0,0);hab,tot=F.habit(use,p,day)
    g=lambda f,n,s:[float(ob.look(r,f,p,h)) if s else n for h in range(3)]
    return dict(br=g('bat_runs',F.NEW_BAT[0],a),bo=g('bat_out',F.NEW_BAT[1],a),bnew=float(a<60),wr=g('bowl_runs',F.NEW_BOWL[0],b),wo=g('bowl_out',F.NEW_BOWL[1],b),wnew=float(b<60),pos=bb.usual(pos,p,day),hab=hab,tot=tot)
OK=lambda b:not({'wides','noballs'}&set(b.get('extras',{})))
WK=lambda b:sum(v['kind'] not in('retired hurt','retired not out') for v in b.get('wickets',[]))
for y in ys:
    for s in json.load(open(f'leap-results/fun/opt/{y}.json'))['bat']:
        m=M[s['id']];day=s['date'];g=m['info']['registry']['people'];k=s['inn'];inn=m['innings'][k];d=[(o['over'],b) for o in inn['overs'] for b in o['deliveries']];j=s['j'];b=d[j][1]
        if m['innings'][1].get('target',{}).get('overs',20)!=20 or m['info']['outcome'].get('method'): continue
        new={g[q['in']] for q in b.get('replacements',{}).get('match',[]) if q['team']==inn['team']}
        if s['who'] in new: drop+=1;continue
        r=fits[y];cs={};c=lambda p:cs.setdefault(p,card(r,p,day))
        xi=bb.side_now(m)
        for kk,i2 in enumerate(m['innings'][:k+1]):
            for o in i2['overs']:
                for q,bb2 in enumerate(o['deliveries']):
                    if kk==k and bb2 is b: break
                    for q2 in bb2.get('replacements',{}).get('match',[]): xi[q2['team']].add(g[q2['in']]);xi[q2['team']].discard(g.get(q2.get('out'),''))
                else: continue
                break
        fld=next(t for t in m['info']['teams'] if t!=inn['team']);faced=defaultdict(int);sp=defaultdict(list);leg=sc=lost=0;since=99
        for ov,z in d[:j]:
            faced[g[z['batter']]]+='wides' not in z.get('extras',{});w=g[z['bowler']]
            if not sp[w] or sp[w][-1]!=ov: sp[w].append(ov)
            sc+=z['runs']['total'];ok=OK(z);leg+=ok;since+=ok
            if WK(z): lost+=1;since=0
        ov=leg//6;l0=leg%6;cur=g[d[j-1][1]['bowler']] if l0 else None
        if leg>=114 or lost>9 or lost<1: continue
        bow=[p for p in sorted(xi[fld]) if c(p)['tot']>=6 or sp[p]][:12]
        bowl=[]
        for p in bow:
            v=[o for o in sp[p] if o<ov] if l0 else sp[p];bowl.append((c(p),len(v),v[-1] if v else -9))
        if l0 and cur not in bow: continue
        opts=[(p,q) for p,q in zip(s['opts'],s['P']) if p not in new]
        if len(opts)<2: continue
        tg=sum(z['runs']['total'] for o in m['innings'][0]['overs'] for z in o['deliveries'])+1 if k else None
        R=W=n=0
        for _,z in d[j:]:
            if n>=12: break
            R+=z['runs']['total'];W+=min(1,WK(z));n+=OK(z)
        pr=pw=n=0
        for _,z in d[:j][::-1]:
            if n>=12: break
            pr+=z['runs']['total'];pw+=min(1,WK(z));n+=OK(z)
        rest=sorted((p for p,_ in opts),key=lambda p:c(p)['pos'])
        out.append(dict(id=s['id'],year=y,inn=k,n=ov,legal=l0,now=bow.index(cur) if l0 else -9,score=sc,lost=lost,since=since,target=tg,par=par(day),mate=c(s['mate']),matef=faced[s['mate']],strike=g[b['batter']]==s['who'],
            opts=[(p,q,c(p)) for p,q in opts],rest=rest,who=s['who'],bowl=bowl,other=[c(p) for p in sorted(xi[fld],key=lambda p:c(p)['pos'])],theirs=[c(p) for p in sorted(xi[inn['team']]) if c(p)['tot']>=6],y=R-5.5*W,before=pr-5.5*pw,runs=R,wk=W,win=(F.curve.label(m)),leg=leg))
pickle.dump(out,open('leap-results/fun/batj.pkl','wb'),4);print(len(out),'wickets; dropped substitutes',drop,round(time.time()-t0),'s')
