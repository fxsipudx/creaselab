/* Shares out the overs left. It failed docs/research/judge.md part 7, so the site does
   not use it. Only the first over needs one legal plan behind it: a man who would
   leave the innings impossible is left out, and does not spoil the others. */
"use strict";
const Cap = require("../website/js/captain.js"), price = Cap.price, unused = Cap.unused;
/* Overs a man could be asked for: four in all, and no more than he usually bowls
   (`cap`, from his last 15 games) unless he is already past that today. */
function spare(C, id, used, lifted) {
  var b = C.players[id], cap = b && b.cap !== undefined && !lifted ? b.cap : 4;
  return Math.max(0, Math.min(4 - used, used ? Math.max(cap - used, 1) : cap));
}

/* Best legal way to share the overs left: four each, never two in a row. One
   solve prices every choice for the next over, including what it leaves for
   later, so using up a good bowler early is charged for.
   The batters and today's form count for the next over only.
   With a `squad` (ids) only real bowlers are used, unless they cannot fill the
   overs. Without one, OTHER stands for anyone not used yet. */
var saved = {}, count = 0;
function solve(C, t, value, form, squad) {
  var key = JSON.stringify([C.built, t.done, t.spells, t.last, t.pair, value, form, squad]);
  if (saved[key]) return saved[key];
  var out = null, tries = squad ? [[0, 0], [1, 0], [1, 1]] : [[0, 1], [1, 1]];
  for (var i = 0; i < tries.length && !out; i++) out = share(C, t, value, form, squad, tries[i][0], tries[i][1]);
  if (count++ > 500) { saved = {}; count = 0; }
  return (saved[key] = out);
}
function share(C, t, value, form, squad, lifted, anyone) {
  var start = t.done, span = 20 - start, who = Object.keys(t.spells).concat(unused(C, t, squad)), left = [], prices = [], step = [], size = 1;
  if (anyone) who.push("OTHER");
  var K = who.length, full = 0;
  who.forEach(function (id, i) {
    var other = id === "OTHER", row = [];
    left.push(other ? span : spare(C, id, (t.spells[id] || []).length, lifted));
    for (var n = start; n < 20; n++) row.push(price(C, other ? "" : id, n, value, n === start ? t.pair : null, n === start && form ? form[id] : null) + (other ? 0.001 : 0));
    prices.push(row); step.push(size); full += left[i] * size; size *= left[i] + 1;
  });
  /* A state is the overs each man has left and who bowled last; the over follows from it. */
  var memo = new Float64Array(size * K).fill(-1e9), pick = new Int8Array(size * K);
  function go(n, prev, code) {
    if (n === span) return 0;
    var at = code * K + prev;
    if (memo[at] > -1e9) return memo[at];
    var cost = Infinity, best = -1;
    for (var i = 0; i < K; i++) {
      if ((i === prev && who[i] !== "OTHER") || Math.floor(code / step[i]) % (left[i] + 1) < 1) continue;
      var c = prices[i][n] + go(n + 1, i, code - step[i]);
      if (c < cost - 1e-9) { cost = c; best = i; }
    }
    memo[at] = cost; pick[at] = best;
    return cost;
  }
  var each = {}, first = -1;
  for (var i = 0; i < K; i++) {
    if (left[i] < 1 || t.last[who[i]]) continue;
    each[who[i]] = prices[i][0] + go(1, i, full - step[i]);
    if (each[who[i]] < Infinity && (first < 0 || each[who[i]] < each[who[first]] - 1e-9)) first = i;
  }
  if (first < 0) return null;
  var overs = [{ over: start + 1, bowler: who[first] }], prev = first, code = full - step[first];
  for (var n = 1; n < span; n++) {
    go(n, prev, code);
    prev = pick[code * K + prev]; code -= step[prev];
    overs.push({ over: start + n + 1, bowler: who[prev] });
  }
  return { cost: each[who[first]], overs: overs, best: who[first], miss: function (id) { return each[id] - each[who[first]]; } };
}
module.exports = Object.assign({}, Cap, { solve: solve });
