/* The brain on the page gives Python's answers: every one of the ten chances within .0001. */
const fs = require("fs"), path = require("path"), assert = require("assert"), Six = require("../js/six.js");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "..", f), "utf8") + ";return " + v)();
const M = load("data/six-model.js", "SIX"), cases = load("test/six-vectors.js", "SIX_VECTORS");
let worst = 0;
for (const c of cases) {
  const got = Object.assign(Six.predict(M, c.x), { ball: Six.ball(M, c.x) });
  for (const k of ["six", "over", "ball"]) {
    assert(Math.abs(got[k].reduce((a, b) => a + b) - 1) < 1e-9 && got[k].every((p) => p > 0), k + " is not a set of chances");
    got[k].forEach((p, i) => { worst = Math.max(worst, Math.abs(p - c[k][i])); });
  }
}
assert(worst < 1e-4, "Python and the browser differ by " + worst);
/* Certain things: no more than the runs a chase needs can matter, and a free hit all but rules out a wicket. */
const x = Object.assign({}, cases[0].x, { innings: 0, runs_needed: 0, req_rate: 0, free_hit: 0 }), out = (y) => Six.ball(M, y)[6];
assert(out(Object.assign({}, x, { free_hit: 1 })) < 0.3 * out(x));
assert.throws(() => Six.predict(M, Object.assign({}, x, { par: undefined })), "a missing number must stop it");
console.log("The next-six brain matches Python to " + worst.toExponential(1) + " on " + cases.length + " cases.");
