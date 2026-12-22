/* node website/test/parity.js : the browser engine must agree with the Python engine. */
const fs = require("fs"), path = require("path"), assert = require("assert");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "..", f), "utf8") + ";return " + v)();
const E = load("data/engine-data.js", "ENGINE"), cases = load("test/vectors.js", "VECTORS");
const { leverage, evidence } = require("../js/engine.js");
let worst = 0, models = 0;
const near = (a, b) => { worst = Math.max(worst, Math.abs(a - b)); assert(Math.abs(a - b) < 1e-9, `${a} vs ${b}`); };
const key = s => [s.completed, s.score, s.wickets, s.target].join(",");
const boundaries = [
  { state: { completed: 10, score: 99, wickets: 8, target: 100 }, tie: false },
  { state: { completed: 10, score: 99, wickets: 9, target: 100 }, tie: true },
  { state: { completed: 10, score: 98, wickets: 9, target: 100 }, tie: false },
];
for (const c of cases) {
  const l = leverage(E, c.state), p = c.leverage;
  assert.strictEqual(l === null, p === null);
  if (l) {
    models++;
    const tie = c.state.target - c.state.score === 1 && c.state.wickets === 9;
    near(l.chasing, p.chasing);
    assert.strictEqual(l.afterWicket === null, tie);
    assert.strictEqual(p.extra_wicket_defender_pp === null, tie);
    if (tie) {
      assert.strictEqual(l.extraWicketDefenderPp, null);
      assert.strictEqual(p.local_runs_per_wicket, null);
      assert.strictEqual(p.extra_wicket_result, "regulation_tie");
    } else {
      assert(
        p.extra_wicket_result === undefined || p.extra_wicket_result === null,
        "regulation-tie marker outside its boundary"
      );
      near(l.extraWicketDefenderPp, p.extra_wicket_defender_pp);
    }
    near(l.extraRunChaserPp, p.extra_run_chaser_pp);
    if (c.state.target - c.state.score === 1) {
      assert.strictEqual(l.afterRun, 1);
      near(p.extra_run_chaser_pp, 100 * p.defending);
    }
    if (c.state.wickets === 9 && c.state.target - c.state.score > 1) assert.strictEqual(l.afterWicket, 0);
  }
  const e = evidence(E, c.state), q = c.evidence;
  assert.strictEqual(e.matches, q.matches);
  assert.strictEqual(e.medianRuns, q.median_runs);
  for (const [a, b] of [["metPace", "batting_met_pace"], ["metPaceNoLoss", "batting_met_pace_no_loss"], ["wicket", "any_dismissal"], ["won", "eventual_chase_won"]]) {
    assert.strictEqual(e[a].count, q[b].count); assert.strictEqual(e[a].matches, q[b].matches);
    if (e[a].matches) { near(e[a].low, q[b].wilson95[0]); near(e[a].high, q[b].wilson95[1]); }
  }
}
for (const b of boundaries) {
  const c = cases.find(x => key(x.state) === key(b.state));
  assert(c, `missing boundary fixture ${key(b.state)}`);
  const l = leverage(E, b.state), p = c.leverage;
  assert(l && p, `boundary fixture ${key(b.state)} has no win estimate`);
  if (b.state.target - b.state.score === 1) {
    assert.strictEqual(l.afterRun, 1);
    near(p.extra_run_chaser_pp, 100 * p.defending);
  }
  if (b.tie) {
    assert.strictEqual(l.afterWicket, null);
    assert.strictEqual(l.extraWicketDefenderPp, null);
    assert.strictEqual(p.extra_wicket_defender_pp, null);
    assert.strictEqual(p.local_runs_per_wicket, null);
    assert.strictEqual(p.extra_wicket_result, "regulation_tie");
  } else {
    assert.notStrictEqual(l.afterWicket, null);
    assert(
      p.extra_wicket_result === undefined || p.extra_wicket_result === null,
      "regulation-tie marker outside its boundary"
    );
    if (b.state.wickets === 9) assert.strictEqual(l.afterWicket, 0);
  }
}
console.log(`${cases.length} chases agree (${models} with a win estimate), including ${boundaries.length} explicit boundary fixtures. Largest difference ${worst.toExponential(1)}.`);
