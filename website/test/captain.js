/* node website/test/captain.js : captain and brain against Python, legal plans, and sense. */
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
  const t = Cap.tally(c.balls), p = Cap.pick(C[c.league], t), form = Cap.today(C, c.balls);
  assert.deepEqual(Object.keys(p).sort(), Object.keys(c.p).sort());
  for (const k in p) worst = Math.max(worst, Math.abs(p[k] - c.p[k]));
  for (const value of [0, 8]) {
    const plan = Cap.solve(C, t, value, form), used = {};
    assert.equal(plan.overs.length, 20 - t.done);
    plan.overs.forEach((o, i) => {
      if (o.bowler === "OTHER") return;
      used[o.bowler] = (used[o.bowler] || 0) + 1;
      assert(used[o.bowler] + t.spells[o.bowler].length <= 4, "over the limit");
      assert(i ? plan.overs[i - 1].bowler !== o.bowler : !t.last[o.bowler], "two in a row");
    });
    /* Any legal order drawn at random must cost at least as much. */
    for (let r = 0; r < 150; r++) {
      const left = {}; Object.keys(t.spells).forEach((b) => (left[b] = 4 - t.spells[b].length));
      let prev = null, sum = 0;
      for (let n = t.done; n < 20; n++) {
        const ok = Object.keys(left).filter((b) => left[b] > 0 && b !== prev && !(n === t.done && t.last[b])), b = ok[Math.floor(Math.random() * (ok.length + 0.3))], first = n === t.done;
        if (b) left[b]--;
        sum += Cap.price(C, b || "", n, value, first ? t.pair : null, first ? form[b] : null) + (b ? 0 : 0.001);
        prev = b || null;
      }
      assert(sum >= plan.cost - 1e-6, "a better legal plan exists");
    }
  }
}
assert(worst < 2e-3, "next-bowler gap " + worst);
/* A wicket's worth stays in range, and no pick beats the best plan. */
let sense = 0;
for (const m of Object.values(LIVE)) for (const innings of [0, 1]) for (let n = 36; n <= 108; n += 12) for (let lost = 0; lost < 9; lost += 2) for (const rate of [0.9, 1.3, 1.7]) {
  const s = { innings, n, lost, score: Math.round(n * rate), target: innings ? 185 : null };
  if (innings && s.score >= 183) continue;
  const k = Cap.worth(Curve, m, s); assert(k >= 2 && k <= 15); sense++;
}
for (const c of V.pick.slice(0, 40)) {
  const t = Cap.tally(c.balls), form = Cap.today(C, c.balls), plan = Cap.solve(C, t, 8, form), costs = Cap.able(t).map((p) => plan.miss(p));
  assert(costs.every((x) => x > -1e-9), "a pick beat the best plan");
}
console.log(`Next-bowler chances match Python to ${worst.toExponential(1)}, the brain to ${brain.toExponential(1)} on ${V.brain.length} cases. ${V.pick.length * 2} plans are legal and none of ${V.pick.length * 300} random plans is better. ${sense} situations make sense.`);
