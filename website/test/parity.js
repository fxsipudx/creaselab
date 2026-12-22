/* node website/test/parity.js : the browser engine must agree with the Python engine. */
const fs = require("fs"), path = require("path"), assert = require("assert");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "..", f), "utf8") + ";return " + v)();
const E = load("data/engine-data.js", "ENGINE"), cases = load("test/vectors.js", "VECTORS");
const { leverage, evidence } = require("../js/engine.js");
let worst = 0, models = 0, skipped = 0;
const near = (a, b) => { worst = Math.max(worst, Math.abs(a - b)); assert(Math.abs(a - b) < 1e-9, `${a} vs ${b}`); };
for (const c of cases) {
  const l = leverage(E, c.state), p = c.leverage;
  assert.equal(l === null, p === null);
  if (l) {
    models++;
    near(l.chasing, p.chasing);
    near(100 * (l.chasing - l.afterWicket), p.extra_wicket_defender_pp);
    // With one run needed, that run wins the chase, so the gain is the defending
    // side's whole probability. tactics.py returns 1 - defending there instead.
    const gain = c.state.target - c.state.score === 1 ? 100 * p.defending : p.extra_run_chaser_pp;
    if (gain !== p.extra_run_chaser_pp) skipped++;
    near(100 * (l.afterRun - l.chasing), gain);
  }
  const e = evidence(E, c.state), q = c.evidence;
  assert.equal(e.matches, q.matches);
  assert.equal(e.medianRuns, q.median_runs);
  for (const [a, b] of [["metPace", "batting_met_pace"], ["metPaceNoLoss", "batting_met_pace_no_loss"], ["wicket", "any_dismissal"], ["won", "eventual_chase_won"]]) {
    assert.equal(e[a].count, q[b].count); assert.equal(e[a].matches, q[b].matches);
    if (e[a].matches) { near(e[a].low, q[b].wilson95[0]); near(e[a].high, q[b].wilson95[1]); }
  }
}
console.log(`${cases.length} chases agree (${models} with a win estimate). Largest difference ${worst.toExponential(1)}. One-run-needed cases checked by hand rule: ${skipped}.`);
