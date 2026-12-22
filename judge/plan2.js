const fs=require('fs'),Cap=require('./planner.js');
for(const y of process.argv.slice(2)){const C=JSON.parse(fs.readFileSync(`leap-results/fun/opt/${y}.json`)).brain,D=JSON.parse(fs.readFileSync(`leap-results/fun/opt/${y}.plan.json`));C.built=y;let T=0,mx=0,fake=0,bad=0,lift=0;
 for(const r of D.rows){const bl=D.bl[r.key].slice(0,r.upto),t=Cap.tally(bl),form=Cap.today(C,bl);t.pair=r.pair;t.done=r.n;const h=Cap.phase(r.n);
  for(const p in r.info){C.players[p]=C.players[p]||{h:0};C.players[p].cap=r.info[p][0];}
  const sq=r.pool,a=process.hrtime.bigint(),pl=Cap.solve(C,t,5.5,form,sq),ms=Number(process.hrtime.bigint()-a)/1e6;T+=ms;mx=Math.max(mx,ms);
  if(pl.overs.some(o=>o.bowler==='OTHER'))fake++;
  const u={};pl.overs.forEach((o,i)=>{if(o.bowler==='OTHER')return;u[o.bowler]=(u[o.bowler]||0)+1;const s=(t.spells[o.bowler]||[]).length;if(s+u[o.bowler]>4||(i?pl.overs[i-1].bowler===o.bowler:t.last[o.bowler]))bad++;if(s+u[o.bowler]>Math.max(C.players[o.bowler].cap,s+1))lift=lift;});
  r.miss=r.pool.map(p=>{const v=pl.miss(p);return Number.isFinite(v)?v:null});r.now=[];r.wp=[];
  for(const p of r.pool){const e=Cap.effect(C,p,r.n,r.pair,form[p]),w=Cap.odds(C.wicket[h],e.lift);r.now.push(e.runs-5.5*(w-C.wicket[h]));r.wp.push(w)}r.rec=r.pool.map(p=>!!C.players[p].wr)}
 console.log(y,'choices',D.rows.length,'plans with a made-up bowler',fake,'illegal',bad,'ms mean',(T/D.rows.length).toFixed(1),'max',mx.toFixed(0));
 D.rows.forEach(r=>{delete r.x});fs.writeFileSync(`leap-results/fun/opt/${y}.planp.json`,JSON.stringify(D.rows))}
