import json,numpy as np,pickle
from collections import defaultdict
src=open('judge/judge2.py').read();exec(src[:src.index("def slope")].replace('range(500)','range(300)'))
F=pickle.load(open('leap-results/futures.pkl','rb'))['balls'];bat=defaultdict(list)
# batting strength and how set the pair was, from the first two balls of the over
for x in F: 
    k=(int(x[1]),int(x[2]),int(x[3]))
    if len(bat[k])<6: bat[k].append((x[10]-5.5*x[11],x[8]))
prev=np.full(len(R),np.nan);q=np.zeros((len(R),2))
for y in range(2010,2027):
    O=json.load(open(f'leap-results/fun/opt/{y}.json'))['inn'];net=defaultdict(float)
    for k,v in O.items():
        for b in v: net[k,b['over']]+=b['charged']-5.5*b['credit']
    for i,r in enumerate(R):
        if r['year']==y: prev[i]=net[f"{r['id']}|{r['inn']}",r['over']-1]
for i,r in enumerate(R):
    v=bat.get((int(r['id']),r['inn'],r['over']-1));q[i]=np.array(v)[:2].mean(0) if v else 0
def b(y,X):
    X=np.column_stack(X);f=lambda w:np.linalg.solve((X*w[:,None]).T@X,(X*w[:,None]).T@y)[0];z=[f(w) for w in W];return '%+.2f [%+.2f, %+.2f]'%(f(np.ones(len(y))),*np.quantile(z,[.025,.975]))
p=T['price'];print('fake check, over BEFORE the choice:',b(base(prev),[p]))
S=np.column_stack([S,q]);print('real, also allowing for who is batting and how set:',b(base(np.array([r['y1'] for r in R],float)),[p]))
runs=np.array([r['runs'] for r in R],float);wk=np.array([r['wk'] for r in R],float);print('team runs that over:',b(base(runs),[p]),' wickets:',b(base(wk),[p]));print('win chance swing, points per promised run:',b(base(100*np.array([r['swing'] for r in R])),[p]))
