"""Part 10. What each eleven was worth on paper, and the first-innings runs, every men's T20."""
import sys,json,pickle,time,zipfile;sys.path.insert(0,'.');sys.dont_write_bytecode=True
import numpy as np
from collections import defaultdict
from companion import early,ratings
import batting_brain as bb,over_brain as ob
t0=time.time();rt=pickle.load(open('leap-results/fun/bat5-ratings.pkl','rb'));T,num=rt['T'],rt['num']
C=json.load(open('leap-results/fun/opt/2020.json'))['brain'];NOW=np.array([[.52,.98],[.53,1.25]]);NEW=np.array([[ob.NEW[f]]*3 for f in('bat_runs','bat_out','bowl_runs','bowl_out')])
hist=bb.positions();_,games=early.history();print('history',round(time.time()-t0),flush=True)
def rate(y,p): return T[y][:,num[p]] if p in num else NEW
def batnet(r):
    a=r[:2].mean(1);e=[NOW[t,0]*a[t]+NOW[t,1]*(r[t]-a[t]) for t in(0,1)];return e[0]-5.5*e[1]
def bowlprice(r):
    o=[]
    for h in range(3):
        w=C['wicket'][h];z=np.log(w/(1-w))+C['out']['eo'][h]*(r[3,h]-C['usual']['eo'][h]);o.append(C['run']['wr'][h]*(r[2,h]-C['usual']['wr'][h])-5.5*(1/(1+np.exp(-z))-w))
    return np.array(o)@np.array([6,9,5])/20
def share(w):
    """Twenty overs by usual overs a match, four at most."""
    w=np.array(w)+.02;lo,hi=0,1e4
    for _ in range(60): m=(lo+hi)/2;lo,hi=(m,hi) if np.minimum(4,m*w).sum()<20 else (lo,m)
    return np.minimum(4,hi*w)
usual=lambda p,d:(lambda v:(sum(v)+17)/(len(v)+2))(early.before(hist.get(p,[]),d,15))
load_=lambda p,d:(lambda v:sum(v)/len(v) if v else 0.)(early.before(games.get(p,[]),d,15))
rows=[];slot=np.zeros((11,3));ns=0;seen=set();ms=[]
for lg,path in ratings.archives():
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.endswith('.json') and n not in seen:
                m=json.loads(z.read(n));i=m['info']
                if i['gender']=='male' and i.get('balls_per_over',6)==6 and i['dates'][0]>='2012' and i['dates'][0]<'2027': seen.add(n);ms.append((lg,n[:-5],m))
print('matches',len(ms),round(time.time()-t0),flush=True);skip=0
for lg,mid,m in ms:
    i=m['info'];inns=[x for x in m['innings'] if not x.get('super_over')][:2];d=i['dates'][0];y=int(d[:4])
    if len(inns)<2 or i['outcome'].get('method') or inns[1].get('target',{}).get('overs',20)!=20: continue
    f=inns[0];balls=[(o['over'],b) for o in f.get('overs',[]) for b in o['deliveries']]
    if any(r.get('reason')=='impact_player' for x in inns for o in x.get('overs',[]) for b in o['deliveries'] for r in b.get('replacements',{}).get('match',[])): skip+=1;continue
    xi=bb.side_now(m);g=i['registry']['people'];a=f['team'];b_=next((t for t in i['teams'] if t!=a),None)
    if b_ is None or len(xi[a])!=11 or len(xi[b_])!=11: continue
    if y<2018:
        ns+=1;po={}
        for ov,b in balls:
            for p in(b['batter'],b['non_striker']): po.setdefault(p,len(po))
            if 'wides' not in b.get('extras',{}) and po[b['batter']]<11: slot[po[b['batter']],ratings.phase(ov)]+=1
    o=sorted(xi[a],key=lambda p:usual(p,d));w=[load_(p,d) for p in sorted(xi[b_])]
    rows.append(dict(id=mid,lg=lg,year=y,bat=f"{a}|{lg}|{i.get('season',y)}",bowl=f"{b_}|{lg}|{i.get('season',y)}",net=np.array([batnet(rate(y,p)) for p in o]),vb=float(share(w)@np.array([bowlprice(rate(y,p)) for p in sorted(xi[b_])])),runs=sum(b['runs']['total'] for _,b in balls),n=len(balls)))
slot/=ns;print('balls faced by place',slot.round(1).tolist())
for r in rows: r['va']=float((slot*r.pop('net')).sum())
pickle.dump(dict(rows=rows,slot=slot),open('leap-results/fun/swap.pkl','wb'));print(len(rows),'innings; skipped with Impact Players',skip,round(time.time()-t0))
