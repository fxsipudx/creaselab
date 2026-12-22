"""Add usual overs, habit and rest-of-innings results to every past choice from over 7."""
import sys,json;sys.path.insert(0,'.');sys.dont_write_bytecode=True
import zipfile,numpy as np
from collections import defaultdict
from bisect import bisect_left
from companion import ratings
H=defaultdict(list);U=defaultdict(list);date={}
for lg,path in ratings.archives():
    with zipfile.ZipFile(path) as z:
        for nm in z.namelist():
            if not nm.endswith('.json'): continue
            m=json.loads(z.read(nm));i=m['info']
            if i['gender']!='male': continue
            g=i['registry']['people'];d=i['dates'][0];c=defaultdict(int);date[nm[:-5]]=d
            for inn in m['innings'][:2]:
                for o in inn.get('overs',[]):
                    if o['deliveries'] and o['over']<20: w=g[o['deliveries'][0]['bowler']];c[w]+=1;U[w].append((d,o['over']))
            for side in i['players'].values():
                for p in side: H[g[p]].append((d,c[g[p]]))
for v in (*H.values(),*U.values()): v.sort()
def past(v,d,k): return [x for _,x in v[:bisect_left(v,(d,-1))][-k:]]
for y in range(2010,2027):
    D=json.load(open(f'leap-results/fun/opt/{y}.b20.json'));out=[]
    for r in D['rows']:
        if r['n']<6: continue
        b=D['bl'][r['key']];d=date[r['id']];sq=sorted(set(r['pool'])|{x['bowler'] for x in b[:r['upto']]});info={}
        for p in sq:
            h=past(H[p],d,15);u=np.bincount(past(U[p],d,40),minlength=20).astype(float);n=r['n'];near=u[n]+.5*(u[n-1]+(u[n+1] if n<19 else 0))
            info[p]=[sorted(h)[-2] if len(h)>1 else (h[0] if h else 0),float(np.mean(h)) if h else 0.,(near+.3)/(u.sum()+6)]
        r['info']=info;r['rest']=sum(x['charged']-5.5*x['credit'] for x in b[r['upto']:]);r['took']=any(x['credit'] for x in b[r['upto']:] if x['over']==r['n']+1);out.append(r)
    json.dump(dict(rows=out,bl=D['bl']),open(f'leap-results/fun/opt/{y}.plan.json','w'))
