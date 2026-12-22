// Part 10, test 3. node judge/impact3.js FOLDER: the five named at the toss and which one came on.
const fs=require('fs'),I=require('../website/js/impact.js'),T=JSON.parse(fs.readFileSync('leap-results/fun/impact.json')),D=process.argv[2],out=[];let c={named:0,unused:0,notNamed:0};
for(const f of fs.readdirSync(D).filter(f=>/^su\d+\.json$/.test(f))){const id=f.slice(2,-5),t=T[id];if(!t||t.day<'2025')continue;const s=JSON.parse(fs.readFileSync(D+'/'+f)),sh={};if(!s.rosters)continue;
 s.rosters.forEach(r=>sh[r.team.displayName]=(r.roster||[]).map(p=>({id:p.athlete.id,name:p.athlete.displayName})));const got=I.read(s,sh);
 for(const k in got){const o=got[k].options;if(!o||o.length!==5)continue;c.named++;const w=t.swaps.find(w=>w.team===k);if(!w){c.unused++;continue}
  const man=sh[k].find(p=>p.id===w.on),hit=man&&I.find(man.name,o.map((name,i)=>({id:i,name})));if(!hit){c.notNamed++;continue}
  out.push({id,day:t.day,team:k,options:o,k:hit.id,inn:w.inn,n:w.n,on:w.names[0]})}}
fs.writeFileSync('leap-results/fun/impact-options.json',JSON.stringify(out));console.log(out.length,'choices',c);
