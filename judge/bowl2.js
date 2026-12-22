const fs=require('fs'),Cap=require('../website/js/captain.js');
for(const y of process.argv.slice(2)){const C=JSON.parse(fs.readFileSync(`leap-results/fun/opt/${y}.json`)).brain,D=JSON.parse(fs.readFileSync(`leap-results/fun/opt/${y}.b20.json`));
 for(const r of D.rows){const form=Cap.today(C,D.bl[r.key].slice(0,r.upto)),h=Cap.phase(r.n);r.pr=[];r.pw=[];r.ph=r.pool.map(p=>[0,1,2].map(j=>{const e=Cap.effect(C,p,[0,6,15][j]);return e.runs-5.5*(Cap.odds(C.wicket[j],e.lift)-C.wicket[j])}));
  for(const p of r.pool){const e=Cap.effect(C,p,r.n,r.pair,form[p]);r.pr.push(e.runs);r.pw.push(Cap.odds(C.wicket[h],e.lift)-C.wicket[h])}}
 fs.writeFileSync(`leap-results/fun/opt/${y}.b20p.json`,JSON.stringify(D.rows))}
