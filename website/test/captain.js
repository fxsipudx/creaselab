/* node website/test/captain.js : the next-bowler model against Python, and legal plans. */
const fs = require("fs"), path = require("path"), assert = require("assert");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "..", f), "utf8") + ";return " + v)();
const C = load("data/captain-data.js", "CAPTAIN"), cases = load("test/captain-vectors.js", "CAPTAIN_VECTORS"), Cap = require("../js/captain.js");
let worst = 0, plans = 0;
for (const c of cases) {
  const t = Cap.tally(c.balls), p = Cap.pick(C[c.league], t);
  assert.deepEqual(Object.keys(p).sort(), Object.keys(c.p).sort());
  for (const k in p) worst = Math.max(worst, Math.abs(p[k] - c.p[k]));
  const plan = Cap.plan(C, t), used = {};
  assert.equal(plan.overs.length, 20 - t.done);
  plan.overs.forEach((o, i) => {
    if (o.bowler === "OTHER") return;
    used[o.bowler] = (used[o.bowler] || 0) + 1;
    assert(used[o.bowler] + t.spells[o.bowler].length <= 4, "over the limit");
    assert(i ? plan.overs[i - 1].bowler !== o.bowler : !t.last[o.bowler], "two in a row");
  });
  /* Any legal order drawn at random must cost at least as much. */
  for (let r = 0; r < 300; r++) {
    const left = {}; Object.keys(t.spells).forEach((b) => (left[b] = 4 - t.spells[b].length));
    let prev = null, sum = 0;
    for (let n = t.done; n < 20; n++) {
      const ok = Object.keys(left).filter((b) => left[b] > 0 && b !== prev && !(n === t.done && t.last[b])), b = ok[Math.floor(Math.random() * (ok.length + 0.3))];
      if (b) { left[b]--; sum += Cap.cost(C, b, n); } else sum += C.new[Cap.phase(n)] + 0.001;
      prev = b || null;
    }
    assert(sum >= plan.cost - 1e-6, "a cheaper legal plan exists");
  }
  plans++;
}
assert(worst < 2e-3, "next-bowler gap " + worst);
console.log(`${cases.length} over breaks: next-bowler chances match Python to ${worst.toExponential(1)}. ${plans} plans are legal and none of ${plans * 300} random plans is cheaper.`);
