/* node website/test/impact.js : the Impact Player reader, on notes written the way ESPN writes them. */
const assert = require("assert"), fs = require("fs"), path = require("path"), I = require("../js/impact.js"), Cap = require("../js/captain.js");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "..", f), "utf8") + ";return " + v)();
const C = load("data/captain-data.js", "CAPTAIN");
const reds = ["Mohammed Siraj", "Rohit Sharma", "Raghu Sharma", "Kumar Kartikeya", "Travis Head", "David Payne"].map((name, i) => ({ id: "r" + i, name }));
const blues = ["Venkatesh Iyer", "Suyash Sharma", "Tim David"].map((name, i) => ({ id: "b" + i, name }));
const sheets = { "Red Kings": reds, "Blue Giants": blues };
const read = (...notes) => I.read({ rosters: [{ team: { displayName: "Red Kings", abbreviation: "RK" } }, { team: { displayName: "Blue Giants", abbreviation: "BG" } }], notes: notes.map((text) => ({ text })) }, sheets);
const names = (s) => s && s.on && [s.on.name, s.off.name, s.bat, s.at];
for (const [note, want] of [
  ["Red Kings Impact Player Sub: David Payne in for Travis Head (Red Kings innings, 17.5 ov)", ["David Payne", "Travis Head", "Red Kings", 107]],
  ["Red Kings Impact player Sub: K Kartikeya for Mohammad Siraj (Blue Giants innings , 3.3 ov)", ["Kumar Kartikeya", "Mohammed Siraj", "Blue Giants", 21]],
  ["Red Kings Player Sub: David Payne in for Rohit Sharma ( Blue Giants, 8.5)", ["David Payne", "Rohit Sharma", "Blue Giants", 53]],
  ["RK Sub: David Payne in for T Head (Red Kings innings, 19.6 ov)", ["David Payne", "Travis Head", "Red Kings", 120]],
]) assert.deepEqual(names(read(note)["Red Kings"]), want, note);
/* When a name fits two men, or no one, or it is a concussion, say nothing. */
for (const note of ["Red Kings Impact Player Sub: David Payne in for R Sharma (Red Kings innings, 9.6 ov)", "Red Kings Impact Player Sub: Nobody Known in for Travis Head (Red Kings innings, 9.6 ov)",
  "Red Kings Concussion Player Sub: David Payne in for Travis Head (Red Kings innings, 9.6 ov)", "Over 9.2: Review by Red Kings (Bowling), Umpire - A Sub"]) assert(!(read(note)["Red Kings"] || {}).on, note);
assert.deepEqual(read("BG Impact Subs: A One, B Two, C Three, D Four and E Five")["Blue Giants"].options, ["A One", "B Two", "C Three", "D Four", "E Five"]);
/* Before the swap the new man is not there; after it the old one is not. */
const swap = read("Red Kings Impact Player Sub: David Payne in for Travis Head (Blue Giants innings, 6.6 ov)")["Red Kings"];
const has = (ball, first) => I.side(reds, swap, ball, first).map((p) => p.name).filter((n) => /Payne|Head/.test(n)).join();
assert.equal(has({ innings: 0, n: 42, legal: true }, "Blue Giants"), "Travis Head");
assert.equal(has({ innings: 0, n: 43, legal: true }, "Blue Giants"), "David Payne");
assert.equal(has({ innings: 0, n: 42, legal: false }, "Blue Giants"), "David Payne");
assert.equal(has({ innings: 0, n: 100, legal: true }, "Red Kings"), "Travis Head");
assert.equal(has(null, "Blue Giants"), "David Payne");
assert.equal(I.side(reds, undefined).length, 6);
/* A bowler who went off is never offered again, and the bench's share keeps the total at 100%. */
const men = Object.keys(C.players).filter((p) => C.players[p].wr && C.players[p].e && C.players[p].cap === 4).slice(0, 8);
for (const overs of [3, 9]) {
  const balls = Array.from({ length: overs }, (_, i) => ({ over: i + 1, bowler: men[i % 3], pair: [], charged: 7, credit: 0 })), t = Cap.tally(balls), off = men[overs % 3];
  assert(Cap.board(C, C.ipl, t, men, {}, null).some((r) => r.id === off));
  t.gone[off] = 1;
  const rows = Cap.board(C, C.ipl, t, men.filter((p) => p !== off), {}, null, 0.09), other = rows.find((r) => r.id === "OTHER");
  assert(!rows.some((r) => r.id === off) && other.chance >= 0.09 && Math.abs(rows.reduce((a, r) => a + r.chance, 0) - 1) < 1e-9);
}
/* A note with the two men the wrong way round, as ESPN once wrote it. */
assert.deepEqual(names(read("Red Kings Impact Player Subs: David Payne, A One, B Two, C Three and D Four.", "Red Kings Impact Player Sub: Travis Head in for David Payne (Red Kings innings, 1.1 ov)")["Red Kings"]), ["David Payne", "Travis Head", "Red Kings", 7]);
/* Who captains bring on: the same numbers as Python, on real sides. */
/* The notes can come in any order. */
{ const five = "Red Kings Impact Player Subs: David Payne, A One, B Two, C Three and D Four", back = "Red Kings Impact Player Sub: Travis Head in for David Payne (Red Kings innings, 1.1 ov)";
  assert.deepEqual(names(read(back, five)["Red Kings"]), names(read(five, back)["Red Kings"])); }
/* A wrong man is worse than an unknown one. */
assert(!(read("Red Kings Impact Player Sub: David Warner in for Travis Head (Red Kings innings, 1.1 ov)")["Red Kings"] || {}).on, "David Warner is not David Payne");
const one = (name, ...men) => (I.find(name, men.map((n) => ({ name: n }))) || {}).name || null;
for (const [name, men, want] of [["Raghu Sharma", ["Rohit Sharma"], null], ["Ashutosh Sharma", ["Ishant Sharma", "I Sharma"], null], ["Saurabh Dubey", ["Shubham Dubey"], null], ["Musheer Khan", ["M Shahrukh Khan"], null],
  ["Mitch Marsh", ["Mitchell Marsh"], "Mitchell Marsh"], ["M Prasidh Krishna", ["Prasidh Krishna"], "Prasidh Krishna"], ["Lhuandre Pretorius", ["Lhuan-dre Pretorius"], "Lhuan-dre Pretorius"], ["S Dube", ["Shivam Dube", "Saurabh Dubey"], null], ["S Dube", ["Shivam Dube", "Harsh Dubey"], "Shivam Dube"],
  ["R Sharma", ["Rohit Sharma", "Raghu Sharma"], null]]) assert.equal(one(name, ...men), want, name);
const B = load("data/bench-data.js", "BENCH"), V = load("test/bench-vectors.js", "BENCH_VECTORS");
let gap = 0;
for (const c of V) I.scores(B, c.options, c.sheet, c.first).forEach((p, i) => (gap = Math.max(gap, Math.abs(p - c.p[i]))));
assert(V.length >= 40 && gap < 1e-9, "bench gap " + gap);
assert.deepEqual(I.ranked(B, ["A", "B", "C", "D", "E"], [], true).map((o) => o.word), ["Most likely", "Possible", "Possible", "Unlikely", "Unlikely"]);
console.log("Who captains bring on matches Python to " + gap.toExponential(1) + " on " + V.length + " sides. Impact Player notes are read, or left alone when unclear.");
