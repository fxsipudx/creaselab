/* node judge/planner-test.js : every plan is legal, uses real bowlers, and is the cheapest. */
const fs = require("fs"), path = require("path"), assert = require("assert");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "../website", f), "utf8") + ";return " + v)();
const C = load("data/captain-data.js", "CAPTAIN"), P = require("./planner.js"), all = Object.keys(C.players).filter((p) => C.players[p].wr && C.players[p].cap === 4);
let seed = 5; const rnd = (n) => (seed = (seed * 48271) % 2147483647) % n;
/* Cheapest legal finish by trying everything, or Infinity. */
function brute(t, squad, left, n, prev) {
  if (n === 20) return 0;
  let best = Infinity;
  for (const p of squad) if (left[p] > 0 && p !== prev) { left[p]--; best = Math.min(best, P.price(C, p, n, 5.5, n === t.done ? [] : null, null) + brute(t, squad, left, n + 1, p)); left[p]++; }
  return best;
}
let tight = 0, none = 0;
for (let k = 0; k < 3000; k++) {
  const done = 15 + rnd(4), squad = []; while (squad.length < 5 + rnd(2)) { const p = all[rnd(all.length)]; if (!squad.includes(p)) squad.push(p); }
  const spells = {}; let prev = null, ok = true;
  for (let n = 0; n < done; n++) { const can = squad.filter((p) => p !== prev && (spells[p] || []).length < 4); if (!can.length) { ok = false; break; } prev = can[rnd(can.length)]; (spells[prev] = spells[prev] || []).push(n); }
  if (!ok) continue;
  const t = { spells, last: { [prev]: 1 }, done, pair: [] }, left = {}; squad.forEach((p) => (left[p] = 4 - (spells[p] || []).length));
  const want = brute(t, squad, left, done, prev), plan = P.solve(C, t, 5.5, null, squad), fake = plan.overs.some((o) => o.bowler === "OTHER");
  assert.equal(fake, want === Infinity, "a made-up bowler " + (fake ? "was not needed" : "was needed"));
  if (fake) none++; else { assert(Math.abs(plan.cost - want) < 1e-6, "not the cheapest plan"); tight++; }
}
console.log(`${tight} late-innings plans are the cheapest legal ones with real bowlers. ${none} had no legal finish and say so.`);
