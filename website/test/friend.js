/* node website/test/friend.js [match.json ...]
   Checks the friend on made-up matches, and on saved ESPN ball lists if given. */
const fs = require("fs"), path = require("path"), assert = require("assert");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "..", f), "utf8") + ";return " + v)();
const LIVE = load("data/live-data.js", "LIVE"), FRIEND = load("data/friend-data.js", "FRIEND");
const Curve = require("../js/curve.js"), Balls = require("../js/balls.js"), Friend = require("../js/friend.js"), Engine = require("../js/engine.js");
const Captain = require("../js/captain.js"), CAPTAIN = load("data/captain-data.js", "CAPTAIN");
const Batting = require("../js/batting.js"), BATTING = load("data/batting-data.js", "BATTING");
const tools = { curve: Curve, batting: Object.assign({ data: BATTING }, Batting), sheets: {}, captain: Object.assign({ data: CAPTAIN }, Captain), short: Balls.short, start: Balls.chaseStart(Curve), evidence: Engine.evidence };
/* Team sheets: everyone who bats in a made-up match, plus a few who do not. */
const sheets = (items) => { const out = {}; items.forEach((i) => [i.batsman, i.otherBatsman].forEach((p) => { if (!p || !p.athlete || !p.athlete.id) return; const t = (out[i.team.displayName] = out[i.team.displayName] || {}); t[p.athlete.id] = p.athlete.displayName; })); Object.keys(out).forEach((t, k) => { Object.keys(BATTING.players).slice(k * 5, k * 5 + 4).forEach((id) => (out[t][id] = out[t][id] || "Player " + "ABCD"[k] + id.slice(-1))); out[t] = Object.entries(out[t]).map(([id, name]) => ({ id, name })); }); return out; };
const say = (items, names, model) => { const d = Balls.match(Balls.read(items), names, model, Curve, ""); d.league = model.league; return { d, said: Friend.talk(d, FRIEND, tools) }; };

/* A plain made-up match: `seed` decides runs and wickets. */
function invent(seed) {
  let x = seed; const rnd = () => (x = (x * 1103515245 + 12345) % 2147483648) / 2147483648;
  const ids = Object.keys(FRIEND.people), pick = () => ids[Math.floor(rnd() * ids.length)], items = []; let target = 0;
  for (const period of [1, 2]) {
    const bat = Array.from({ length: 11 }, pick), bowl = Array.from({ length: 5 }, pick), tot = {}, faced = {};
    let runs = 0, out = 0, a = 0, b = 1, balls = 0;
    const who = (i) => ({ athlete: { id: bat[i], displayName: FRIEND.people[bat[i]].n }, totalRuns: tot[i] || 0, faced: faced[i] || 0, runs: 0 });
    while (balls < 120 && out < 10 && !(period === 2 && runs >= target)) {
      const r = rnd(), wide = r > 0.96, w = r < 0.05, hit = wide ? 1 : w ? 0 : [0, 0, 1, 1, 1, 2, 4, 6][Math.floor(rnd() * 8)];
      if (!wide) { balls++; faced[a] = (faced[a] || 0) + 1; tot[a] = (tot[a] || 0) + hit; }
      runs += hit; if (w) out++;
      const o = Math.ceil(balls / 6) || 1, bw = bowl[o % 5];
      const batter = who(a); batter.runs = wide ? 0 : hit;
      items.push({ sequence: period * 100000 + items.length, period, scoreValue: hit, text: w ? "edged and taken" : rnd() < 0.3 ? "beaten outside off" : "driven nicely to long off", shortText: "x", team: { displayName: period === 1 ? "Alpha Reds" : "Beta Blues" },
        playType: { description: wide ? "wide" : w ? "out" : hit === 4 ? "four" : hit === 6 ? "six" : hit ? "run" : "no run" }, dismissal: { dismissal: w, type: w ? "caught" : "", batsman: w ? { athlete: { id: bat[a] } } : {} },
        batsman: batter, otherBatsman: who(b), bowler: { athlete: { id: bw, displayName: FRIEND.people[bw].n } }, over: { number: o }, innings: { balls, runs, wickets: out, target: period === 2 ? target : 0, ballLimit: 120 } });
      if (w) { a = Math.max(a, b) + 1; if (a > 10) break; } else if (hit % 2) [a, b] = [b, a];
      if (!wide && balls % 6 === 0) [a, b] = [b, a];
    }
    if (period === 1) target = runs + 1;
  }
  return { items, names: ["Alpha Reds", "Beta Blues"] };
}

function check(items, names, model, step, given) {
  tools.sheets = given || sheets(items);
  const full = say(items, names, model);
  for (const s of full.said) {
    assert(!/undefined|NaN|null|Infinity|\u2014/.test(s.text), "bad words: " + s.text);
    assert(!/would have sent|nobody left would add|would not be my choice|if it were my call|rest of the innings, by my count/i.test(s.text), "unproven batting advice: " + s.text);
    assert(/[.?!]$/.test(s.text) && s.text.length < 260, "bad shape: " + s.text);
  }
  /* Nothing said at a ball may change when the rest of the match is removed. */
  for (let n = step; n < items.length; n += step) {
    const cut = say(items.slice(0, n), names, model), at = cut.d.balls.length;
    assert.deepEqual(cut.said.map((s) => s.at + s.text), full.said.filter((s) => s.at < at).map((s) => s.at + s.text), "a remark used the future, ball " + n);
  }
  return full;
}

let total = 0, n = 0;
for (let seed = 1; seed <= 60; seed++) { const m = invent(seed * 7919); const r = check(m.items, m.names, LIVE[seed % 2 ? "bbl" : "ipl"], 23); total += r.said.length; n++; }
console.log(`${n} made-up matches: no broken words, no remark used the future, ${(total / n).toFixed(0)} remarks each.`);
assert.equal(Balls.dropped("dropped! Tough chance at cover", "no run"), true);
assert.equal(Balls.dropped("dropped over the rope for six", "six"), false);
assert.equal(Balls.dropped("he dropped this length ball into the covers", "run"), false);

for (const f of process.argv.slice(2)) {
  const j = JSON.parse(fs.readFileSync(f)), items = (j.commentary ? j.commentary.items : j).slice().sort((a, b) => a.sequence - b.sequence), names = [...new Set(items.map((i) => i.team.displayName || i.team.name))];
  if (names.length < 2) names.push("The others"); // only one innings saved
  const r = check(items, names, LIVE[/Sixers|Stars|Heat|Renegades/.test(names) ? "bbl" : "ipl"], 9, fs.existsSync(f + ".sheet") ? JSON.parse(fs.readFileSync(f + ".sheet")) : null);
  console.log(`\n=== ${names.join(" v ")}: ${r.said.length} remarks`);
  for (const s of r.said) console.log(`${s.innings ? "chase " : "first "}${String(Math.floor(s.n / 6)).padStart(2)}.${s.n % 6} [${s.kind}] ${s.text}`);
}
