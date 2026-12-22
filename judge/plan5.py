"""Seen afterwards: does the this-over price hold for men not used yet, and for light bowlers?"""
s=open('judge/plan4.py').read();s=s[:s.index("for nm,s in(('all',al)")]
exec(s)
for r in R: r['new']=None
K=[]
for r in A:
    i=[j for j,v in enumerate(r['miss']) if v is not None]
    if r['k'] in i and len(i)>1: K.append([(r['used'][j]==0,r['info'][r['pool'][j]][1]) for j in i])
def ed(f): return np.array([(lambda v,p:v[r['k']]-p@v)(np.array([f(a,b) for a,b in q],float),np.array(r['P'])) for r,q in zip(R,K)])
P=[np.array(r['now']) for r in R]
def part(g):
    o=[]
    for r,q,v in zip(R,K,P):
        w=v*np.array([g(a,b) for a,b in q],float);o.append(w[r['k']]-np.array(r['P'])@w)
    return np.array(o)
new=ed(lambda a,b:a);light=ed(lambda a,b:b<1.5);vl=ed(lambda a,b:a and b<1.5)
xo,xn=part(lambda a,b:not a),part(lambda a,b:a)
print('price for used men, price for unused men, being unused (runs):',fit(N1,[xo,xn,new],al))
a1,a2,a3=part(lambda a,b:not a),part(lambda a,b:a and b>=1.5),part(lambda a,b:a and b<1.5)
print('used | unused regular | unused part-timer | flat cost regular-unused | flat cost part-timer:\n ',fit(N1,[a1,a2,a3,ed(lambda a,b:a and b>=1.5),vl],al))
print('2010-17:',fit(N1,[a1,a2,a3,ed(lambda a,b:a and b>=1.5),vl],yr<2018));print('2018-26:',fit(N1,[a1,a2,a3,ed(lambda a,b:a and b>=1.5),vl],yr>=2018))
print('light bowlers, any (flat):',fit(N1,[nw,light],al))
