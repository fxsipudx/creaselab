// Part 9. node judge/impact2.js FOLDER: ESPN summaries saved as suMATCH.json against Cricsheet.
const fs=require('fs'),I=require('../website/js/impact.js'),T=JSON.parse(fs.readFileSync('leap-results/fun/impact.json')),D=process.argv[2],Y={};
for(const f of fs.readdirSync(D).filter(f=>/^su\d+\.json$/.test(f))){const id=f.slice(2,-5),t=T[id];if(!t)continue;const s=JSON.parse(fs.readFileSync(D+'/'+f)),sheets={};if(!s.rosters){console.log('no team sheet',id);continue}s.rosters.forEach(r=>sheets[r.team.displayName]=(r.roster||[]).map(p=>({id:p.athlete.id,name:p.athlete.displayName})));
 const got=I.read(s,sheets),y=Y[t.day.slice(0,4)]=Y[t.day.slice(0,4)]||{matches:0,real:0,read:0,right:0,time:0,options:0,among:0};y.matches++;
 const old=n=>n.replace('Royal Challengers Bangalore','Royal Challengers Bengaluru');
 for(const w of t.swaps){y.real++;const k=Object.keys(got).find(k=>old(k)===old(w.team)),g=got[k];if(!g||!g.on){if(process.argv[3])console.log('MISSED',id,w.team,w.names,'|',s.notes.filter(n=>/impact|\bfor\b/i.test(n.text)&&!/subs|list/i.test(n.text)).map(n=>n.text).join(' ; '));continue}y.read++;const ok=g.on.id===w.on&&g.off.id===w.off;y.right+=ok;if(!ok)console.log('WRONG',id,w.names,'read as',g.on.name,'for',g.off.name);y.time+=Math.abs((g.at%120)-(w.n%120))<=1}
 for(const k in got){if(got[k].options&&got[k].options.length>=4)y.options++}
 for(const k in got)if(got[k].on&&got[k].options){y.among+=!!I.find(got[k].on.name,got[k].options.map((n,i)=>({id:i,name:n})))}}
console.table(Y);
