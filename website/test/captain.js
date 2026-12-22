/* node website/test/captain.js : captain and brain against Python, and sense. */
const fs = require("fs"), path = require("path"), assert = require("assert");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "..", f), "utf8") + ";return " + v)();
const C = load("data/captain-data.js", "CAPTAIN"), V = load("test/captain-vectors.js", "CAPTAIN_VECTORS"), LIVE = load("data/live-data.js", "LIVE");
const Cap = require("../js/captain.js"), Curve = require("../js/curve.js");
let worst = 0, brain = 0;
for (const c of V.brain) {
  const e = Cap.effect(C, c.bowler, c.over, c.pair, c.live);
  brain = Math.max(brain, Math.abs(e.runs - c.runs), Math.abs(e.lift - c.lift));
}
assert(brain < 1e-9, "brain gap " + brain);
for (const c of V.pick) {
  const t = Cap.tally(c.balls), p = Cap.pick(C[c.league], t);
  assert.deepEqual(Object.keys(p).sort(), Object.keys(c.p).sort());
  for (const k in p) worst = Math.max(worst, Math.abs(p[k] - c.p[k]));
}
assert(worst < 2e-3, "next-bowler gap " + worst);
/* A wicket's worth stays in range, and no pick beats the best plan. */
let sense = 0;
for (const m of Object.values(LIVE)) for (const innings of [0, 1]) for (let n = 36; n <= 108; n += 12) for (let lost = 0; lost < 9; lost += 2) for (const rate of [0.9, 1.3, 1.7]) {
  const s = { innings, n, lost, score: Math.round(n * rate), target: innings ? 185 : null };
  if (innings && s.score >= 183) continue;
  const k = Cap.worth(Curve, m, s); assert(k >= 2 && k <= 15); sense++;
}
/* Overs 1-6: the whole sheet, against Python. The Big Bash failed its test there. */
let early = 0;
for (const c of V.early) {
  const t = Cap.tally(c.balls), p = Cap.chances(C, C[c.league], t, c.squad);
  assert.deepEqual(Object.keys(p).sort(), Object.keys(c.p).sort());
  for (const k in p) early = Math.max(early, Math.abs(p[k] - c.p[k]));
  const rows = Cap.board(C, C[c.league], t, c.squad, {}, null);
  assert(Math.abs(rows.reduce((a, r) => a + r.chance, 0) - 1) < 1e-9 && rows.every((r) => isFinite(r.now) && !t.last[r.id]));
  assert.equal(Cap.board(C, C.bbl, t, c.squad, {}, null), null);
  assert.equal(Cap.board(C, C[c.league], t, null, {}, null), null);
}
assert(V.early.length >= 40 && early < 1e-9, "overs 1-6 gap " + early);
/* The price is the tested one: being unused changes nothing. */
{ const id = Object.keys(C.players).find((p) => C.players[p].wr), t = { spells: {}, last: {}, done: 10, pair: [] };
  assert.equal(Cap.now(C, t, id), Cap.now(C, { ...t, spells: { [id]: [3] } }, id)); }
console.log(`Overs 1-6 match Python to ${early.toExponential(1)}. Next-bowler chances match Python to ${worst.toExponential(1)}, the brain to ${brain.toExponential(1)} on ${V.brain.length} cases. ${sense} situations make sense.`);
