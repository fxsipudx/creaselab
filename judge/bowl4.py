src=open('judge/bowl3.py').read();exec(src[:src.index("al=np.ones")])
from scipy.optimize import linprog
from collections import defaultdict
h=np.where(n<6,0,np.where(n<15,1,2));w=np.array([6,9,5])/20
avg=c(lambda r:np.array(r['ph'])@w);sp=np.array([(lambda v:v[r['k']]-p@v)(np.array(r['ph'])[:,j]-np.array(r['ph'])@w) for r,p,j in zip(R,P,h)])
print('edge spread: average %.2f, phase-special %.2f'%(avg.std(),sp.std()))
for nm,s in(('all',n>=0),('1-6',h==0),('7-15',h==1),('16-20',h==2),('2010-17',yr<2018),('2018-26',yr>=2018)): print('%-8s average | phase-special: %s   || fake: %s'%(nm,fit(Y['y'],[avg,sp],s),fit(pre,[avg,sp],s&ok)))
inn=defaultdict(list);[inn[r['key']].append((r,j)) for r,j in zip(R,h)];G=[];eq=[]
for v in inn.values():
    if len(v)<19: continue
    ph={};do=defaultdict(lambda:[0,0,0])
    for r,j in v:
        for p,q in zip(r['pool'],r['ph']): ph[p]=q
        do[r['pool'][r['k']]][j]+=1
    ids=list(ph);A=np.array([ph[p] for p in ids]);D=np.array([do[p] for p in ids]);need=D.sum(0);m=len(ids)
    ub=np.array([np.repeat(np.eye(m)[i],3) for i in range(m)]);e=np.array([np.tile(np.eye(3)[j],m) for j in range(3)])
    s=linprog(A.ravel(),A_ub=ub,b_ub=np.full(m,4),A_eq=e,b_eq=need,bounds=[(0,b) for _ in range(m) for b in(3,4,3)],method='highs')
    used=D.sum(1);t=linprog(A.ravel(),A_eq=np.vstack([e,ub]),b_eq=np.r_[need,used],bounds=[(0,b) for _ in range(m) for b in(4,4,4)],method='highs')
    if s.success and t.success: G.append((v[0][0]['year'],(A*D).sum()-s.fun,(A*D).sum()-t.fun))
G=np.array(G);print(len(G),'innings: captain v best split %.1f runs promised; of that, same overs per bowler but better timing %.1f'%(G[:,1].mean(),G[:,2].mean()),'| quartiles',np.percentile(G[:,1],[25,50,75]).round(1),'| 2024-26 %.1f / %.1f'%tuple(G[G[:,0]>=2024][:,1:].mean(0)))
