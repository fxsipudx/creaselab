"""Part 10, test 2. Real Impact Player swaps: promised gain against how the match went from there."""
import sys;sys.path.insert(0,'.');sys.dont_write_bytecode=True
exec(open('judge/swap1.py').read().split('rows=[];slot=')[0])  # what a man is worth, as in test 1
from companion import curve
from cricket import load
MB,MW=1.11,.28;slot=pickle.load(open('leap-results/fun/swap.pkl','rb'))['slot'];SIZE=np.array([36,54,30])
M=load('ipl_json.zip');S=curve.Seasons(M);W={y:(me,sd,mo) for y,me,sd,mo in S.years(2023,2027)};rows=[];skip=0
def bat(p,xi,y,d,left):
    """His usual place in the order, and only the balls of each phase still to come."""
    place=sorted(xi,key=lambda q:usual(q,d)).index(p);return float((slot[min(place,10)]*left)@batnet(rate(y,p)))
def cost(xi,y,d,left,done):
    """Runs the overs left should cost beyond usual, nobody over four."""
    if left<=0: return 0.
    w=np.array([load_(p,d) for p in xi])+.02;cap=np.array([max(0,4-done.get(p,0)) for p in xi],float);lo,hi=0,1e4
    for _ in range(60): m=(lo+hi)/2;lo,hi=(m,hi) if np.minimum(cap,m*w).sum()<left else (lo,m)
    return float(np.minimum(cap,hi*w)@np.array([bowlprice(rate(y,p)) for p in xi]))
for mid,m in M:
    i=m['info'];d=i['dates'][0];y=int(d[:4])
    if y<2023: continue
    won=curve.label(m);inns=[x for x in m['innings'] if not x.get('super_over')][:2]
    if won is None or i['outcome'].get('method') or len(inns)<2 or inns[1].get('target',{}).get('overs')!=20: skip+=1;continue
    g=i['registry']['people'];one=inns[0]['team'];xi=bb.side_now(m);target=inns[1]['target']['runs'];me,sd,mo=W[y];par=S.par(d)
    assert all(len(v)==11 for v in xi.values()),mid
    for k,x in enumerate(inns):
        n=score=lost=0;out=set();done={};ot=next(t for t in xi if t!=x['team'])
        for o in x['overs']:
            for b in o['deliveries']:
                for r in b.get('replacements',{}).get('match',[]):
                    if r['reason']!='impact_player': continue
                    t,on,off=r['team'],g[r['in']],g[r['out']];new=xi[t]-{off}|{on};left=np.clip(np.cumsum(SIZE)-n,0,SIZE)/SIZE;mine=t==x['team']
                    bl=left if mine else np.ones(3)*(k==0)               # his side's batting still to come
                    wl=0 if mine and k else 20 if mine else 20-n/6         # and its bowling
                    dn={} if mine else done
                    va=bat(on,new,y,d,bl)-(0 if off in out else bat(off,xi[t],y,d,bl));vb=cost(sorted(xi[t]),y,d,wl,dn)-cost(sorted(new),y,d,wl,dn)
                    st=(k,n,score,lost,target if k else 0);sg=1 if t==one else -1
                    def p(gain): s=(k,n,score+(0 if k else sg*gain),lost,target+sg*gain if k else 0);q=curve.predict(mo,s,par,me,sd);return q if sg>0 else 1-q
                    rows.append((mid,y,va,vb,p(0),p(MB*va+MW*vb)-p(0),p(va+vb)-p(0),won if sg>0 else 1-won));xi[t]=new
                n+=not({'wides','noballs'}&set(b.get('extras',{})));score+=b['runs']['total']
                for z in b.get('wickets',[]):
                    if z['kind']!='retired hurt': lost+=1;out.add(g[z['player_out']])
            done[g[o['deliveries'][0]['bowler']]]=done.get(g[o['deliveries'][0]['bowler']],0)+1
ids=np.array([r[0] for r in rows]);_,ix=np.unique(ids,return_inverse=True);yr,va,vb,p0,pr,raw,won=np.array([r[1:] for r in rows],float).T
print(len(rows),'swaps,',ix.max()+1,'matches, skipped matches',skip,'| promised runs: batting mean %.1f sd %.1f, bowling mean %.1f sd %.1f | win chance promised mean %.1f sd %.1f points'%(va.mean(),va.std(),vb.mean(),vb.std(),100*pr.mean(),100*pr.std()))
print('curve before the swap said %.1f%%, happened %.1f%%'%(100*p0.mean(),100*won.mean()))
rng=np.random.default_rng(7);mem=[np.where(ix==j)[0] for j in range(ix.max()+1)]
def slope(x,v): x=x-x.mean();return x@(v-v.mean())/(x@x)
def show(nm,x,k):
    v=won-p0;kk=np.zeros(len(x),bool);kk[k]=1;z=[]
    for _ in range(4000):
        q=np.concatenate([mem[j] for j in rng.integers(0,len(mem),len(mem))]);q=q[kk[q]];z.append(slope(x[q],v[q]))
    a,b=np.percentile(z,[2.5,97.5]);print('%-28s n=%3d slope %.2f [%.2f, %.2f]%s'%(nm,kk.sum(),slope(x[kk],v[kk]),a,b,'  holds both 0 and 1' if a<0<1<b else ''))
al=np.ones(len(pr),bool);show('JUDGED, all swaps',pr,al);show('without the multipliers',raw,al);show('added more batting',pr,MB*va>MW*vb);show('added more bowling',pr,MB*va<=MW*vb)
