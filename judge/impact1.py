"""Part 9. Real Impact Player swaps from Cricsheet, one line each."""
import csv,json,sys;sys.path.insert(0,'.');sys.dont_write_bytecode=True
from cricket import load
from companion.captain import espn
E=espn();out={}
for i,m in load('ipl_json.zip'):
    d=m['info'];g=d['registry']['people']
    if d['dates'][0]<'2023': continue
    v=[]
    for k,inn in enumerate(m['innings'][:2]):
        n=0
        for o in inn['overs']:
            for b in o['deliveries']:
                for r in b.get('replacements',{}).get('match',[]):
                    if r['reason']=='impact_player': v.append(dict(team=r['team'],on=E.get(g[r['in']]),off=E.get(g[r['out']]),names=[r['in'],r['out']],inn=k,n=n))
                n+=not({'wides','noballs'}&set(b.get('extras',{})))
    out[str(i).replace('.json','').split('/')[-1]]=dict(day=d['dates'][0],swaps=v)
json.dump(out,open('leap-results/fun/impact.json','w'));print(len(out),'matches',sum(len(x['swaps']) for x in out.values()),'swaps')
