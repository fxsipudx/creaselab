/* The wicket warning: same numbers as Python, no peeking, and sensible words. */
const fs = require("fs"), path = require("path"), assert = require("assert"), W = require("../js/warn.js");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "..", f), "utf8") + ";return " + v)();
const D = load("data/warn-data.js", "WARN"), B = load("data/batting-data.js", "BATTING"), cases = load("test/warn-vectors.js", "WARN_VECTORS");
let worst = 0;
for (const c of cases) worst = Math.max(worst, Math.abs(W.gap(D, c) - c.gap));
assert(worst < 1e-9, "Python and the browser differ by " + worst);

/* A made-up innings: two set men, a wicket at the end of over 8. */
const man = (id, faced) => ({ id, name: "Man " + id, faced, runs: faced }), sheet = [1, 2, 3, 4, 5].map((i) => man("x" + i, 0));
function innings(n, wickets = {}) {
  const balls = []; let lost = 0, a = 0, b = 0, next = 3, s = "x1";
  for (let i = 1; i <= n; i++) {
    a++; const out = !!wickets[i]; lost += out;
    const striker = man(s, a);
    balls.push({ innings: 0, n: i, legal: true, over: Math.ceil(i / 6), score: i, lost, out, gone: out ? striker : null, striker, other: man("x2", b) });
    if (out) { s = "x" + next++; a = 0; }
    if (i % 6 === 0) b += 1;
  }
  return { balls, model: { par: 170 } };
}
const at = (n, w) => W.moment(B, "ipl", innings(n, w), sheet);
assert.equal(at(5), null); assert.equal(at(48).n, 8); assert.deepEqual(at(48).last, [6, 0]); assert.equal(at(48).empty, false);
assert.deepEqual(at(51), at(48), "the over in progress must not change the warning");
assert.equal(at(51, { 50: 1 }), null, "a wicket this over ends the warning");
assert.equal(at(48, { 48: 1 }).empty, true); assert.equal(at(48, { 48: 1 }).since, 0); assert.equal(Math.min(...at(48, { 48: 1 }).faced), 0); assert.deepEqual(at(48, { 45: 1 }).last, [6, 1]); assert.equal(at(48, { 45: 1 }).since, 3);
assert.equal(at(114), null, "over 20 is not judged");
assert(W.moment(B, "ipl", innings(48, { 48: 1 }), null), "works without a team sheet");
assert.equal(W.read(Object.assign({}, D, { leagues: [] }), B, "ipl", innings(48), sheet), null, "a league that failed stays silent");
/* Words: riskier batters can only raise it, and a reason must match the word. */
const base = at(48), bat = (o) => Object.assign({}, base, { batters: [[0, o], [0, o]] });
assert(W.gap(D, bat(0.03)) > W.gap(D, bat(0)) && W.gap(D, bat(0)) > W.gap(D, bat(-0.03)));
assert.equal(W.word(D, W.gap(D, bat(0.04))), "higher"); assert(/more often/.test(W.why(D, bat(0.04), "higher"))); assert(!/less often/.test(W.why(D, bat(0.04), "higher")));
assert(!/new batter/.test(W.why(D, Object.assign({}, base, { faced: [30, 20] }), "lower")));
console.log("Wicket warning matches Python to " + worst.toExponential(1) + " on " + cases.length + " cases, and says nothing once a wicket falls.");
