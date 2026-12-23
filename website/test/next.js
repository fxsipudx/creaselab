/* The next six balls on the page: reads the ball list right, stays silent when it should, and gives reasons that add up. */
const fs = require("fs"), path = require("path"), assert = require("assert"), N = require("../js/next.js"), Six = require("../js/six.js");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "..", f), "utf8") + ";return " + v)();
const D = load("data/six-model.js", "SIX"), M = load("data/six-men.js", "SIXMEN"), U = load("data/six-usual.js", "SIXUSUAL"), close = (a, b, e = 1e-9) => assert(Math.abs(a - b) < e, a + " is not " + b);
const men = Object.keys(M.men), bats = men.filter((k) => M.men[k][2]).slice(0, 4), bowls = men.filter((k) => M.men[k][3]).slice(0, 3);

/* A small innings, written as [runs off the bat, what]. The batters cross on odd runs, as they do. */
function innings(list) {
  const out = []; let n = 0, score = 0, lost = 0, next = 2, on = [bats[0], bats[1]];
  for (const [runs, what] of list) {
    const legal = what !== "wide" && what !== "no ball", total = runs + (legal ? 0 : 1), over = Math.floor(n / 6) + 1, striker = { id: on[0], name: "S" }, other = { id: on[1], name: "O" };
    if (legal) n++;
    score += total; if (what === "out") lost++;
    out.push({ innings: 0, n, legal, over, runs: total, batRuns: what === "wide" ? 0 : runs, score, lost, out: what === "out", gone: striker, striker, other, kind: what || "run", text: "", bowler: { id: bowls[(over - 1) % 3], name: "A Bowler" } });
    if (what === "out") on[0] = bats[next++];
    if (runs % 2) on.reverse();
    if (legal && n % 6 === 0) on.reverse();
  }
  return out;
}
const list = [[1], [4], [0, "wide"], [0, "out"], [2], [1], [0], [6], [0, "no ball"]], b = innings(list), at = (k) => N.state(M, "bbl", 168, b.slice(0, k), null);
/* Before a ball: nobody known, no bowler. */
assert.deepEqual([at(0).x.striker_known, at(0).x.bowlers_averaged, at(0).x.legal_left, at(0).x.since_wkt], [0, 0, 120, 0]);
/* Crossed for one; a wide is not a ball faced; after a wicket the new man is unknown. */
assert.equal(at(1).striker, bats[1]); assert.deepEqual([at(3).x.str_faced, at(3).x.str_runs, at(3).x.legal_bowled, at(3).x.over_balls], [1, 4, 2, 2]);
assert.deepEqual([at(4).x.new_batter_unknown, at(4).x.striker_known, at(4).x.partner_known, at(4).x.wickets, at(4).x.since_wkt], [1, 0, 1, 1, 0]);
/* The over ends: no bowler, the averages of those who can bowl next (nobody yet), ends change. */
assert.deepEqual([at(7).x.over_begun, at(7).x.bowlers_averaged, at(7).x.over_balls, at(7).x.match_runs], [0, 0, 0, 0]);
assert.equal(at(8).x.over_begun, 1); assert.equal(at(8).bowler, bowls[1]);
/* A no-ball brings a free hit; the ball after a wide does not. */
assert.equal(at(9).x.free_hit, 1); assert.equal(at(3).x.free_hit, 0);
/* It never looks ahead. */
assert.deepEqual(at(5), N.state(M, "bbl", 168, b.concat(b).slice(0, 5), null));

const match = (balls) => ({ balls, now: balls[balls.length - 1], model: { par: 168 }, closed: false }), long = innings(Array.from({ length: 50 }, (_, i) => [[1], [0], [4], [2], [0], [1]][i % 6]));
const r = N.read(D, M, U, "bbl", match(long));
close(r.six.reduce((a, c) => a + c), 1, 1e-6); close(r.ball.reduce((a, c) => a + c), 1, 1e-6); close(r.usual.six.reduce((a, c) => a + c), 1, 1e-3); close(r.usual.ball.reduce((a, c) => a + c), 1, 1e-3);
assert.equal(r.left, 6); close(r.big, r.six[3] + r.six[4] + r.six[8] + r.six[9]);
/* Silent: a ball missing, a shortened match, an innings that is over. */
assert.equal(N.read(D, M, U, "bbl", match(long.slice(0, 20).concat(long.slice(21)))), null);
assert.equal(N.read(D, M, U, "bbl", Object.assign(match(long), { why: "Shortened" })), null);
assert.equal(N.read(D, M, U, "bbl", Object.assign(match(long), { closed: true })), null);
/* Reasons add up to the very difference the page shows, all the way through the innings and the chase. */
const chase = (n, target) => { const c = long.slice(0, n).map((b) => Object.assign({}, b, { innings: 1, target })); return Object.assign(match(innings(Array.from({ length: 120 }, () => [1])).concat(c)), { now: Object.assign({}, c[n - 1]) }); };
for (const q of [r, N.read(D, M, U, "bbl", match(long.slice(0, 7))), N.read(D, M, U, "ipl", match(long.slice(0, 24))), N.read(D, M, U, "ipl", chase(40, 121)), N.read(D, M, U, "bbl", chase(12, 121))])
  for (const k of ["big", "wicket"]) {
    close(q.pushes.reduce((s, p) => s + p[k], 0), q[k] - q.usual[k], 1e-9);
    const net = [...N.because(q, k, "Dubey").matchAll(/\(([+−])(\d+)\)/g)].reduce((s, m) => s + (m[1] === "+" ? 1 : -1) * m[2], 0);
    assert(Math.abs(net - 100 * (q[k] - q.usual[k])) < 3.6, "the words say " + net + ", the page shows " + 100 * (q[k] - q.usual[k]));
  }
/* Every ordinary moment is at its own ball. */
U.typical.forEach((t, k) => t.forEach((row, n) => { const c = (x) => row[U.cols.indexOf(x)]; assert.deepEqual([c("league"), c("innings"), c("legal_bowled"), c("over_balls"), c("legal_left")], [k >> 1, k & 1, n, n % 6, 120 - n]); }));
/* What has not happened lately is rare, not impossible: only the first ball and the last few have true noughts. */
U.chances.forEach((t) => t.slice(1, 114).forEach((p) => assert(p.every((v) => v > 0))));
/* The lean for the first six overs: nought changes nothing, more means more runs, and it stops at over seven. */
const tilts = (t) => [[[t, 0], [0, 0]], [[t, 0], [0, 0]]], early = Object.assign({}, r.x, { legal_bowled: 6 }), flat10 = N.lean(tilts(0), early, r.six);
flat10.forEach((v, i) => close(v, r.six[i])); assert(N.big(N.lean(tilts(0.2), early, r.six)) > N.big(r.six) && N.big(N.lean(tilts(-0.2), early, r.six)) < N.big(r.six));
assert.equal(N.lean(tilts(0.2), Object.assign({}, early, { legal_bowled: 36 }), r.six), r.six);
/* A chase stops at its target. */
for (const need of [1, 2, 3]) { const p = Six.predict(D, Object.assign({}, r.x, { innings: 1, runs_needed: need, req_rate: 6 * need / 12, legal_bowled: 108, over_balls: 0, legal_left: 12, over_begun: 0 })); assert(N.big(p.six) < 1e-4 && N.big(p.over) < 1e-4, "need " + need + " and it says " + N.big(p.six)); }
/* The win chance after each ball is averaged over every way it can happen. */
const flat = N.after(D, r.kinds, () => 0.4); flat.forEach((v) => close(v, 0.4));
const ways = N.after(D, r.kinds, (legal, runs, out) => runs + 100 * out + 1000 * legal);
close(ways[0], 1000); close(ways[1], 1001); close(ways[4], 1006, 1e-6); assert(ways[2] > 1002 && ways[2] < 1003 && ways[3] > 1004 && ways[3] < 1005 && ways[5] > 1090 && ways[5] < 1102 && ways[6] > 1 && ways[6] < 3);
const say = (v) => N.because({ x: r.x, pushes: v }, "wicket", "Dubey");
assert.equal(say([{ part: "batters", wicket: 0.052 }, { part: "bowler", wicket: -0.03 }]), "Pushing it up: these two batters (+5). Holding it down: Dubey bowling to them (−3).");
/* A man still to come is never called one of these two. */
assert.equal(N.because({ x: Object.assign({}, r.x, { new_batter_unknown: 1, wickets: 1 }), pushes: [{ part: "batters", wicket: 0.04 }, { part: "settled", wicket: -0.07 }] }, "wicket"), "Holding it down: a new batter coming in (−3).");
assert(/Nobody has faced/.test(N.because({ x: Object.assign({}, r.x, { legal_bowled: 0, over_begun: 0 }), pushes: r.pushes }, "big")));
assert(/Nothing here/.test(say([{ part: "batters", wicket: 0.01 }])));
/* What is not named is still counted. */
assert.equal(say([{ part: "batters", wicket: 0.05 }, { part: "rest", wicket: -0.08 }]), "Pushing it up: these two batters (+5). Holding it down: other things (−8).");
assert.equal(N.known(r), "It knows both batters and the bowler."); assert.equal(N.known({ x: { new_batter_unknown: 1 } }), "Not known yet: the batters, and who bowls next.");
/* A better batter can only help the runs. */
const better = Object.assign({}, r.x, { str_bat_runs: r.x.str_bat_runs + 0.2 }); assert(N.big(Six.predict(D, better).six) > r.big);
/* The page: the slots are all there, and switching to an empty match hides the live parts. */
const page = fs.readFileSync(path.join(__dirname, "../live.html"), "utf8"), live = fs.readFileSync(path.join(__dirname, "../js/live.js"), "utf8");
for (const m of live.matchAll(/slot\("([\w-]+)"/g)) for (const end of ["-body", "-none"]) assert(page.includes('id="' + m[1] + end + '"'), m[1] + end + " is not on the page");
for (const m of live.matchAll(/\$\("([\w-]+)"\)/g)) assert(page.includes('id="' + m[1] + '"'), m[1] + " is not on the page");
console.log("The next six balls: reads the list right, says nothing when unsure, and its reasons add up.");
