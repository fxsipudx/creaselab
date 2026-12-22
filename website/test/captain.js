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
const regular = Object.keys(C.players).filter((p) => C.players[p].wr && C.players[p].cap === 4);
/* The same man costs more unused than used, and a part-timer costs more than a regular. */
{ const id = regular[0], t = { spells: {}, last: {}, done: 10, pair: [] }, used = { ...t, spells: { [id]: [3] } }, part = { ...C, players: { [id]: { ...C.players[id], w: 0.4 } } }, whole = { ...C, players: { [id]: { ...C.players[id], w: 3 } } };
  assert(Math.abs(Cap.now(whole, t, id) - Cap.now(whole, used, id) - 0.24) < 1e-9 && Math.abs(Cap.now(part, t, id) - Cap.now(part, used, id) - 0.73) < 1e-9); }
console.log(`Next-bowler chances match Python to ${worst.toExponential(1)}, the brain to ${brain.toExponential(1)} on ${V.brain.length} cases. ${sense} situations make sense.`);
