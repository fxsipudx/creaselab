"""All leagues: every arrival with its options, and every ball with its context."""
import sys,json,pickle,time,zipfile;sys.path.insert(0,'.');sys.dont_write_bytecode=True
import numpy as np
from bisect import bisect_left
from collections import defaultdict,deque
from concurrent.futures import ThreadPoolExecutor
from companion import ratings
import batting_brain as bb,over_brain as ob
t0=time.time();say=lambda *a:print(round(time.time()-t0),*a,flush=True)
B=ratings.Balls();ys=range(2012,2027);say('balls')
with ThreadPoolExecutor(3) as ex: fits=dict(zip(ys,ex.map(lambda y:ratings.fit(B,f'{y}-01-01'),ys)))
num=B.players;del B;say('fits')
F=('bat_runs','bat_out','bowl_runs','bowl_out');T={}
for y,r in fits.items():
    a=np.stack([np.where((r[f[:-5] if f.endswith('runs') else f[:-4]]if 0 else r['bat_balls' if f[:3]=='bat' else 'bowl_balls'])[:,None]>0,r[f],ob.NEW[f]) for f in F])
    T[y]=a.astype('f4')
pickle.dump(dict(T=T,num=num),open('leap-results/fun/bat5-ratings.pkl','wb'),4)
hist=bb.positions();days={p:[d for d,_ in v] for p,v in hist.items()};say('positions')
cache={}
def usual(p,day):
    k=(p,day)
    if k not in cache:
        i=bisect_left(days.get(p,[]),day);v=[x for _,x in hist.get(p,())[max(0,i-15):i]];cache[k]=(sum(v)+17)/(len(v)+2)
    return cache[k]
bad=lambda b:bool({'wides','noballs'}&set(b.get('extras',{})))
SOFT=('retired hurt','retired not out')
arr=[];balls=[];seen_ids=set();mi=-1;subs=0
ms=[]
for lg,path in ratings.archives():
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.endswith('.json'):
                m=json.loads(z.read(n));i=m['info']
                if i['gender']=='male' and i.get('balls_per_over',6)==6 and i['dates'][0]>='2011': ms.append((i['dates'][0],lg,n[:-5],m))
ms.sort(key=lambda a:a[:3]);say('matches',len(ms));tot=defaultdict(lambda:deque(maxlen=60))
for day,lg,mid,m in ms:
    if mid in seen_ids: continue
    seen_ids.add(mid);info=m['info'];y=int(day[:4]);inns=[i for i in m['innings'] if not i.get('super_over')][:2]
    if len(inns)<2 or info['outcome'].get('method') or inns[1].get('target',{}).get('overs',20)!=20: continue
    par=np.mean(tot[lg]) if len(tot[lg])>=10 else 155.;t1=sum(b['runs']['total'] for o in inns[0].get('overs',[]) for b in o['deliveries'])
    tot[lg].append(t1)
    if y<2012: continue
    mi+=1;g=info['registry']['people'];xi=bb.side_now(m);R=T[y]
    for k,inn in enumerate(inns):
        bat=inn['team'];d=[(o['over'],b) for o in inn.get('overs',[]) for b in o['deliveries']];tg=t1+1 if k else 0
        seen=[];score=lost=leg=0;faced=defaultdict(int);made=defaultdict(int);ent={};log=[];last=(0,0);base=len(balls)
        for j,(ov,b) in enumerate(d):
            fresh=set()
            for q in b.get('replacements',{}).get('match',[]):
                xi[q['team']].add(g[q['in']]);xi[q['team']].discard(g.get(q.get('out'),''));fresh.add(g[q['in']])
            pair=[g[b['batter']],g[b['non_striker']]];new=[p for p in pair if p not in seen]
            for p in new: ent[p]=(leg,lost,-1)
            if j and len(new)==1 and lost and leg<114:
                who=new[0];mate=next(p for p in pair if p!=who) if pair[0]!=pair[1] else None
                pool=sorted(p for p in xi[bat] if p not in seen and (p not in fresh))
                if who in fresh: subs+=1
                elif mate and who in pool and len(pool)>1:
                    rec=lambda a,c:(sum(x[0] for x in log[-c:len(log)-a or None]),sum(x[1] for x in log[-c:len(log)-a or None]))
                    q=[num[p] if p in num else -1 for p in pool]
                    e=np.array([R[:2,i] if i>=0 else [[ob.NEW['bat_runs']]*3,[ob.NEW['bat_out']]*3] for i in q],'f4')
                    r12,w12=rec(0,12);r36,w36=rec(12,36)
                    ent[who]=(leg,lost,len(arr))
                    arr.append(dict(id=mid,m=mi,lg=lg,year=y,inn=k,leg=leg,score=score,lost=lost,target=tg,par=par,matef=faced[mate],mater=made[mate],mate=R[:2,num[mate]].copy(),outf=last,r12=r12,w12=w12,r36=r36,w36=w36,opts=pool,k=pool.index(who),pos=np.array([usual(p,day) for p in pool]),e=e,ball=base+j,n=len(log)))
            seen+=new;s=pair[0];wide='wides' in b.get('extras',{});faced[s]+=not wide;made[s]+=b['runs']['batter']
            ws=[w for w in b.get('wickets',[]) if w['kind'] not in SOFT];o1=any(g[w['player_out']]==s for w in ws)
            for w in b.get('wickets',[]): last=(faced[g[w['player_out']]],made[g[w['player_out']]])
            le,lo,ai=ent[s]
            balls.append((mi,y,k,num[s],num[g[b['bowler']]],leg,ov,faced[s],wide,b['runs']['batter'],o1,b['runs']['total'],len(ws),le,lo,ai,lost,score,tg,par,bad(b)))
            log.append((b['runs']['total'],len(ws)));score+=b['runs']['total'];lost+=len(ws)+sum(w['kind']=='retired hurt' for w in b.get('wickets',[]));leg+=not bad(b)
pickle.dump(dict(arr=arr,balls=np.array(balls,'f4')),open('leap-results/fun/bat5.pkl','wb'),4)
say(len(arr),'arrivals',len(balls),'balls',mi+1,'matches; subs dropped',subs)
