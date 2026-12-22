const fs=require('fs'),W='website',load=(f,v)=>new Function(fs.readFileSync(W+'/'+f,'utf8')+';return '+v)();
const Cap=require('./captain-part1.js'),Curve=require('../website/js/curve.js'),LIVE=load('data/live-data.js','LIVE').ipl;
for(const y of process.argv.slice(2)){const R=JSON.parse(fs.readFileSync(`leap-results/fun/opt/${y}.json`)),C=R.brain,out=[];
 for(const r of R.bowl){if(r.new)continue;const all=R.inn[r.id+'|'+r.inn],balls=all.filter(b=>b.over<r.over),t=Cap.tally(balls),ab=Cap.able(t);
  if(t.done!==r.over-1||ab.length+1!==r.P.length||ab.length<2)continue;
  const n=r.over-1,h=Cap.phase(n),form=Cap.today(C,balls),v=Cap.worth(Curve,Object.assign({},LIVE,{par:r.par}),r.state),pl=Cap.solve(C,t,v,form),net=q=>q.reduce((s,b)=>s+b.charged-5.5*b.credit,0);
  const raw=p=>{const b=C.players[p]||{},k=!!b.wr;return 6*((k?b.wr[h]:C.fresh.wr)-5.5*(k?b.eo[h]:C.fresh.eo))};
  const ov=all.filter(b=>b.over===r.over&&b.bowler===r.who);
  out.push({id:r.id,year:r.year,inn:r.inn,over:r.over,score:r.state.score,lost:r.state.lost,target:r.state.target||0,par:r.par,k:ab.indexOf(r.who),P:r.P.slice(0,-1),
   price:ab.map(p=>Cap.price(C,p,n,5.5,t.pair,form[p])),raw:ab.map(raw),plan:ab.map(p=>pl.miss(p)),used:ab.map(p=>t.spells[p].length),fig:ab.map(p=>{const l=t.live[p];return (l[1]-5.5*l[2])/(l[0]+24)}),known:ab.map(p=>!!(C.players[p]||{}).wr),
   y1:net(ov),runs:r.runs,wk:r.wk,y2:net(all.filter(b=>b.over>=r.over)),swing:r.swing,won:r.won})}
 fs.writeFileSync(`leap-results/fun/opt/${y}.judge.json`,JSON.stringify(out));console.log(y,out.length)}
