// Part 8. The page's own prices for overs 1-6 in both leagues, and Big Bash overs 7-20.
const fs=require('fs'),Cap=require('../website/js/captain.js'),dir='leap-results/fun/opt/';
for(const y of process.argv.slice(2)){const C=JSON.parse(fs.readFileSync(`${dir}${y}.json`)).brain,out=[];
 const price=(r,bl,lg)=>{const form=Cap.today(C,bl),h=Cap.phase(r.n);r.league=lg;r.pr=[];r.pw=[];for(const p of r.pool){const e=Cap.effect(C,p,r.n,r.pair,form[p]);r.pr.push(e.runs);r.pw.push(Cap.odds(C.wicket[h],e.lift)-C.wicket[h])}out.push(r)};
 for(const lg of ['ipl','bbl']){const f=`${dir}${y}.${lg}.early.json`;if(!fs.existsSync(f))continue;
  for(const r of JSON.parse(fs.readFileSync(f))){const i=r.pool.map((_,j)=>j).filter(j=>r.total[j]>=6||r.used[j]);if(!i.includes(r.k)||i.length<2)continue;
   const s=i.reduce((a,j)=>a+r.P[j],0),bl=r.bl;delete r.bl;r.P=i.map(j=>r.P[j]/s);r.pool=i.map(j=>r.pool[j]);r.used=i.map(j=>r.used[j]);r.k=i.indexOf(r.k);price(r,bl,lg)}}
 const g=`${dir}${y}.bbl.b20.json`;if(fs.existsSync(g)){const D=JSON.parse(fs.readFileSync(g));for(const r of D.rows)if(r.n>=6)price(r,D.bl[r.key].slice(0,r.upto),'bbl')}
 fs.writeFileSync(`${dir}${y}.p8.json`,JSON.stringify(out))}
