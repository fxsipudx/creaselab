/* node website/test/batting.js : who comes in against Python, and who suits the moment. */
const fs = require("fs"), path = require("path"), assert = require("assert");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "..", f), "utf8") + ";return " + v)();
const D = load("data/batting-data.js", "BATTING"), V = load("test/batting-vectors.js", "BATTING_VECTORS"), B = require("../js/batting.js");
let worst = 0;
for (const c of V) { const p = B.choice(D, c.pool, { h: c.h, lost: c.lost, mate: c.mate }); c.pool.forEach((id, i) => (worst = Math.max(worst, Math.abs(p[id] - c.p[i])))); }
assert(worst < 1e-9, "choice gap " + worst);
/* Planted players: better is better, a death hitter suits the death, and the usual choice is zero. */
const plain = { h: 0, pos: 5, n: 50, r: [0, 0, 0], o: [0, 0, 0] };
const T = Object.assign({}, D, { players: { star: { ...plain, r: [0.3, 0.3, 0.3], o: [-0.01, -0.01, -0.01] }, tail: { ...plain, pos: 9, r: [-0.4, -0.4, -0.4], o: [0.05, 0.05, 0.05] }, ok: plain, closer: { ...plain, r: [-0.2, -0.2, 0.4] } } });
const pool = ["ok", "tail", "star", "closer"], at = [0, 1, 2].map((h) => { const c = B.choice(T, pool, { h, lost: 3, mate: 0 }), s = B.suits(T, c, h); assert(Math.abs(pool.reduce((a, id) => a + c[id] * s[id], 0)) < 1e-9); assert(s.star > s.ok && s.ok > s.tail); return s; });
assert(at[0].closer < at[0].ok && at[2].closer > at[2].ok);
/* By hand: 10 x (.52 x .3 + 5.5 x .53 x .01) for the star over a plain man. */
assert(Math.abs(at[1].star - at[1].ok - 1.8515) < 1e-9);
assert.equal(B.solve, undefined, "the unproven batting order must stay off the site");
console.log(`Next-batter chances match Python to ${worst.toExponential(1)} on ${V.length} cases. Who suits the moment is sensible for planted batters.`);
