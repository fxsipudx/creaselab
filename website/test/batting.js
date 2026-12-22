/* node website/test/batting.js : who comes in against Python, and a sensible order. */
const fs = require("fs"), path = require("path"), assert = require("assert");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "..", f), "utf8") + ";return " + v)();
const D = load("data/batting-data.js", "BATTING"), V = load("test/batting-vectors.js", "BATTING_VECTORS"), B = require("../js/batting.js");
let worst = 0;
for (const c of V) { const p = B.choice(D, c.pool, { h: c.h, lost: c.lost, mate: c.mate }); c.pool.forEach((id, i) => (worst = Math.max(worst, Math.abs(p[id] - c.p[i])))); }
assert(worst < 1e-9, "choice gap " + worst);
/* Planted players: a clearly better batter must never cost runs by going in first. */
const plain = { h: 0, pos: 5, n: 50, r: [0, 0, 0], o: [0, 0, 0] };
const T = Object.assign({}, D, { players: { mate: plain, star: { ...plain, r: [0.3, 0.3, 0.3], o: [-0.01, -0.01, -0.01] }, tail: { ...plain, pos: 9, r: [-0.4, -0.4, -0.4], o: [0.05, 0.05, 0.05] }, ok1: plain, ok2: plain, closer: { ...plain, r: [-0.2, -0.2, 0.6] }, steady: { ...plain, r: [0.1, 0.12, -0.3], o: [-0.015, -0.015, 0.02] } } });
let n = 0;
for (const league of ["ipl", "bbl"]) for (let ball = 12; ball <= 108; ball += 12) {
  const r = B.solve(T, league, ball, "mate", 10, ["ok1", "star", "ok2", "tail"]);
  assert.equal(r[0].id, "star", "star should bat first at " + ball); assert.equal(r[r.length - 1].id, "tail"); n++;
  assert(B.runs(T, league, ball, "mate", 10, ["ok1", "ok2", "star"]) > B.runs(T, league, ball + 6, "mate", 10, ["ok1", "ok2", "star"]));
}
/* A death hitter waits early and goes in late. */
assert.equal(B.solve(T, "ipl", 30, "mate", 10, ["closer", "steady", "ok1"])[0].id, "steady");
assert.equal(B.solve(T, "ipl", 92, "mate", 10, ["closer", "steady", "ok1"])[0].id, "closer");
console.log(`Next-batter chances match Python to ${worst.toExponential(1)} on ${V.length} cases. The order is sensible in ${n + 2} planted situations.`);
