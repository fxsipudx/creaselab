/* node website/test/sense.js : things every cricket fan knows. Each check is here
   because the site once got it wrong. */
const fs = require("fs"), path = require("path"), assert = require("assert");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "..", f), "utf8") + ";return " + v)();
const LIVE = load("data/live-data.js", "LIVE"), C = load("data/captain-data.js", "CAPTAIN"), F = load("data/friend-data.js", "FRIEND"), V = load("test/captain-vectors.js", "CAPTAIN_VECTORS");
const Curve = require("../js/curve.js"), Cap = require("../js/captain.js"), Balls = require("../js/balls.js"), Friend = require("../js/friend.js"), Engine = require("../js/engine.js");
const failed = [], check = (name, f) => { try { f(); } catch (e) { failed.push(name + ": " + e.message.split("\n")[0]); } };

/* A made-up innings in ESPN's shape. `ball` changes one ball. */
function innings(count, ball, limit = 120, period = 1, target = 0) {
  let runs = 0, out = 0, legal = 0;
  return Array.from({ length: count }, (_, i) => {
    const b = Object.assign({ runs: 1, words: "", kind: "run", wide: false, out: false }, ball ? ball(i) : null), over = Math.floor(legal / 6) + 1;
    if (!b.wide) legal++;
    runs += b.runs; if (b.out) out++;
    const who = (k) => ({ athlete: { id: "b" + k, displayName: "Bat " + "ABCDEFGHIJKL"[k] + "son" }, totalRuns: 10, faced: i, runs: b.runs });
    return { sequence: period * 1e5 + i, period, text: b.words, shortText: "x", scoreValue: b.runs, playType: { description: b.wide ? "wide" : b.out ? "out" : b.kind }, dismissal: { dismissal: b.out, type: b.out ? "caught" : "", batsman: b.out ? { athlete: { id: "b0" } } : {} },
      batsman: who(0), otherBatsman: who(1), bowler: { athlete: { id: "w" + (over % 5), displayName: "Bowl " + "VWXYZ"[over % 5] + "man" } }, over: { number: over }, innings: { balls: legal, runs, wickets: out, target, ballLimit: limit }, team: { displayName: period === 1 ? "Reds" : "Blues" } };
  });
}
const lively = (words) => (i) => ({ words, runs: i % 5 ? 1 : 4, kind: i % 5 ? "run" : "four" });
const talk = (items) => { const d = Balls.match(Balls.read(items), ["Reds", "Blues"], LIVE.bbl, Curve, ""); d.league = "bbl"; return Friend.talk(d, F, { short: Balls.short, start: Balls.chaseStart(Curve), evidence: Engine.evidence, captain: Object.assign({ data: C }, Cap), curve: Curve, sheets: {} }).map((s) => s.text); };

check("losing the last wicket never helps", () => {
  for (const [name, m] of Object.entries(LIVE)) for (let n = 1; n < 120; n++) for (let score = Math.floor(n * 0.4); score < n * 2.6 + 10; score += 3) for (let lost = 0; lost < 10; lost++) {
    const p = (s, l) => Curve.firstWin(m, { innings: 0, n, score: s, lost: l, target: null });
    assert(p(score, lost + 1) <= p(score, lost) + 1e-12, `${name} ${score}/${lost} after ${n} balls`);
    assert(p(score + 1, lost) >= p(score, lost) - 1e-12, `a run hurt: ${name} ${score}/${lost} after ${n} balls`);
  }
});
check("all out and the innings break say the same", () => {
  for (const m of Object.values(LIVE)) for (const score of [60, 120, 150, 200]) assert(Math.abs(Curve.firstWin(m, { innings: 0, n: 90, score, lost: 10 }) - Curve.firstWin(m, { innings: 1, n: 0, score: 0, lost: 0, target: score + 1 })) < 1e-12);
});
check("no words about a batter's control without words about his shots", () => {
  const said = talk(innings(60, lively(""))).filter((t) => /in control|Hardly a mis-hit/.test(t));
  assert.equal(said.length, 0, said[0]);
});
check("he is still called in control when the shots are described", () => {
  const good = "punched firmly through the covers off the middle of the bat";
  assert.equal(Friend.control(good, F.reader), true);
  assert(talk(innings(60, lively(good))).some((t) => /completely in control/.test(t)));
});
check("captains' chances on the page add up to everyone", () => {
  const rare = Object.keys(C.players).filter((p) => C.players[p].wr && C.players[p].cap === 0).slice(0, 2);
  assert(rare.length === 2);
  for (const c of V.pick) {
    const t = Cap.tally(c.balls), rows = Cap.board(C, C[c.league], t, Object.keys(t.spells).concat(rare), {}, null);
    assert(Math.abs(rows.reduce((a, r) => a + r.chance, 0) - 1) < 1e-9, "adds to " + rows.reduce((a, r) => a + r.chance, 0));
    assert(rows.every((r) => !rare.includes(r.id)), "a man who never bowls is listed");
  }
});
check("a missing first innings does not break the page", () => {
  const d = Balls.match(Balls.read(innings(12, null, 120, 2, 150)), ["Reds", "Blues"], LIVE.bbl, Curve, "");
  assert(d.why && d.second === "Blues" && d.first === "Reds", "sides or reason wrong");
});
check("a shortened match counts the balls it really has", () => {
  const said = talk(innings(60, null, 60).concat(innings(40, () => ({ runs: 2 }), 60, 2, 61)));
  assert(said.some((t) => /with 29 balls to spare/.test(t)), said.filter((t) => /to spare/.test(t))[0]);
});
check("nobody is told to attack or defend: that has never been tested", () => {
  const files = ["friend.js", "live.js"].map((f) => fs.readFileSync(path.join(__dirname, "../js", f), "utf8")).join("\n");
  for (const bad of [/to swing/, /No need for/, /over to attack/, /risk is cheap/, /patience pays/, /One way to use/]) assert(!bad.test(files), String(bad));
});
check("two men with one surname are told apart", () => {
  const src = fs.readFileSync(path.join(__dirname, "../js/friend.js"), "utf8");
  assert(/rival === name/.test(src));
});
if (failed.length) { console.error(failed.length + " things every fan knows are wrong:\n- " + failed.join("\n- ")); process.exit(1); }
console.log("10 things every fan knows are right.");
