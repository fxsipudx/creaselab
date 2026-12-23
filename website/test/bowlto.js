const assert = require("assert"), fs = require("fs"), path = require("path"), T = require("../js/bowlto.js");
const D = new Function(fs.readFileSync(path.join(__dirname, "../data/bowlto-data.js"), "utf8") + ";return BOWLTO")();
const near = { usual: [0, 0, 0.2, 0.8, 0, 0], bats: { a: { 2: -0.1 } }, bowls: { x: [0, 0, 0.21, 0.79, 0, 0] } };
assert.deepEqual(T.read(near, [{ id: "a", name: "A" }], [{ id: "x", name: "X" }])[0].who, [], "a hair above usual is not worth naming");
const F = { usual: [0.05, 0.05, 0.2, 0.3, 0.3, 0.1], bats: { a: { 2: 0.1, 3: -0.04, 4: -0.2 }, b: {} }, bowls: { x: [0, 0, 0.2, 0.3, 0.45, 0.05], y: [0, 0, 0.1, 0.2, 0.6, 0.1], z: [0, 0, 0.5, 0.3, 0.1, 0.1] } };
const man = (id) => ({ id, name: id.toUpperCase() }), [a, b, c] = T.read(F, ["a", "b", "c"].map(man), ["x", "y", "z", "spinner"].map(man));
assert.deepEqual(a.slow, ["short of a good length", "good length"], "slowest first"); assert.deepEqual(a.strong, ["full"]);
assert.deepEqual(a.who.map((w) => w.name), ["Y", "X"], "most often first, nobody below the usual share, no unknown bowlers");
assert(b.known && !b.slow.length && !b.who.length); assert(!c.known && !c.slow.length);
assert.deepEqual(T.read(F, [man("a")], [])[0].who, []);
/* Who can bowl: not a man who went off, not the last over's bowler, not after four overs, but he may finish his fourth. */
const ball = (n, who) => ({ innings: 0, n, legal: true, over: Math.ceil(n / 6), bowler: man(who) }), spell = (list, extra) => list.flatMap((w, o) => [1, 2, 3, 4, 5, 6].map((k) => ball(6 * o + k, w))).concat(extra || []);
const names = (b, sheet, swap) => T.can(b, 0, sheet && sheet.map(man), swap).map((q) => q.id).sort().join("");
assert.equal(names(spell(["x", "y"]), ["n", "y"], { on: man("n"), off: man("x") }), "n");
assert.equal(names(spell(["x", "y"]), null, { on: man("n"), off: man("x") }), "", "still off without a team sheet");
assert.equal(names(spell(["x", "y"]), ["x", "y", "z"], {}), "xz");
assert.equal(names(spell(["x", "y"], [ball(13, "x")]), ["x", "y", "z"], {}), "xyz");
assert.equal(names(spell(["x", "y", "x", "y", "x", "y", "x", "y"]), ["x", "y", "z"], {}), "z");
assert.equal(names(spell(["x", "y", "x", "y", "x", "y"], [ball(37, "x")]), ["x", "y", "z"], {}), "xyz", "he can finish his fourth");
assert.equal(names(spell(["x"]), [..."abcdefghijkl"], {}), "", "twelve names and no known swap");
/* The data: nothing too small to name, no full tosses, shares that add up. */
for (const r of Object.values(D.bats)) for (const [k, v] of Object.entries(r)) assert(+k >= 1 && +k <= 5 && Math.abs(v) >= 0.03 - 1e-9);
for (const s of Object.values(D.bowls).concat([D.usual])) assert(Math.abs(s.reduce((p, q) => p + q, 0) - 1) < 0.004);
assert(D.passed.slow < 0 && D.passed.strong > 0);
console.log("Fast-bowling lengths for " + Object.values(D.bats).filter((r) => Object.keys(r).length).length + " batters, and " + Object.keys(D.bowls).length + " fast bowlers' usual lengths.");
