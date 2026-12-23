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
    balls.push({ innings: 0, n: i, legal: true, runs: 1, over: Math.ceil(i / 6), score: i, lost, out, gone: out ? striker : null, striker, other: man("x2", b) });
    if (out) { s = "x" + next++; a = 0; }
    if (i % 6 === 0) b += 1;
  }
  return { balls, model: { par: 170 } };
}
const at = (n, w) => W.moment(B, "ipl", innings(n, w), sheet);
assert.equal(at(5), null); assert.equal(at(48).n, 8); assert.deepEqual(at(48).last, [6, 0]); assert.equal(at(48).empty, false);
assert.deepEqual(Object.assign(at(51), { begun: false }), at(48), "the over in progress must not change the warning");
/* A ball missing from the list: say nothing, though the score is right. */
for (const cut of [(b) => b.slice(-1), (b) => b.slice(0, 20).concat(b.slice(21)), (b) => b.slice(1)]) {
  const d = innings(48); d.balls = cut(d.balls);
  assert.equal(W.moment(B, "ipl", d, sheet), null, "a gap in the ball list");
}
assert.equal(at(51, { 50: 1 }), null, "a wicket this over ends the warning");
assert.equal(at(48, { 48: 1 }).empty, true); assert.equal(at(48, { 48: 1 }).since, 0); assert.equal(Math.min(...at(48, { 48: 1 }).faced), 0); assert.deepEqual(at(48, { 45: 1 }).last, [6, 1]); assert.equal(at(48, { 45: 1 }).since, 3);
assert.equal(at(114), null, "over 20 is not judged");
assert(W.moment(B, "ipl", innings(48, { 48: 1 }), null), "works without a team sheet");
assert.equal(W.read(Object.assign({}, D, { leagues: [] }), B, "ipl", innings(48), sheet), null, "a league that failed stays silent");
/* Words: riskier batters can only raise it, and a reason must match the word. */
assert.equal(at(48).known, false, "made-up men have no record");
assert(!/these two/.test(W.why(D, Object.assign(at(48), { batters: [[0, 0.04], [0, 0.04]] }), "higher")), "no claims about unknown men");
const base = Object.assign(at(48), { known: true }), bat = (o) => Object.assign({}, base, { batters: [[0, o], [0, o]] });
assert(W.gap(D, bat(0.03)) > W.gap(D, bat(0)) && W.gap(D, bat(0)) > W.gap(D, bat(-0.03)));
assert.equal(W.word(D, W.gap(D, bat(0.04))), "higher"); assert(/more often/.test(W.why(D, bat(0.04), "higher"))); assert(!/less often/.test(W.why(D, bat(0.04), "higher")));
assert(!/new batter/.test(W.why(D, Object.assign({}, base, { faced: [30, 20] }), "lower")));
/* The warning is for a whole over. Once it starts the page must not quote the whole-over figure. */
const said = (begun, word) => W.text(D, "ipl", { over: 9, word, begun, why: "Because." });
assert(/33 overs in 100/.test(said(false, "higher").note) && /Because/.test(said(false, "higher").word) && said(false, "usual").note === "");
for (const w of ["higher", "lower", "usual"]) { const t = said(true, w); assert(/Before over 9 began/.test(t.title) && /was/.test(t.word) && !/100/.test(t.note)); }
/* Every panel in the page is hidden when a match without a ball is picked. */
const page = fs.readFileSync(path.join(__dirname, "../live.html"), "utf8"), hide = fs.readFileSync(path.join(__dirname, "../js/live.js"), "utf8").match(/function hide\(\) \{([\s\S]*?)\n  \}/)[1];
for (const m of page.matchAll(/<section[^>]*id="([\w-]+-part)"[^>]*hidden/g)) assert(hide.includes('"' + m[1] + '"'), m[1] + " is left on screen");
/* The scoreboard is ahead by a wicket, a ball or a run: the warning goes. A list that is ahead is fine. */
const line = (overs, wickets, runs) => ({ overs, wickets, runs }), now = { n: 48, lost: 1, score: 60 };
for (const l of [line(8, 1, 60), line("8.0", 1, 60), line(7.6, 1, 60), line(7.5, 1, 59)]) assert.equal(W.late(l, now), false);
for (const l of [line(8, 2, 60), line(8.1, 2, 60), line(8.1, 1, 60), line(8, 1, 61), line(undefined, 1, 60)]) assert.equal(W.late(l, now), true);
console.log("Wicket warning matches Python to " + worst.toExponential(1) + " on " + cases.length + " cases, and says nothing once a wicket falls.");
