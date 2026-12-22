/* Who will the captain pick, who is cheapest, and how to share the overs left.
   pick() mirrors tactical_artifact.probabilities; test/captain.js checks it. */
(function (root) {
  "use strict";
  function phase(n) { return n < 6 ? 0 : n < 15 ? 1 : 2; } // n overs already done
  function rates(t, prior) { return [(t[1] - 1.35 * t[0]) / (t[0] + prior), (t[2] - 0.05 * t[0]) / (t[0] + prior)]; }

  /* One pass over the innings: overs bowled, figures and the pair at the crease. */
  function tally(balls) {
    var t = { spells: {}, live: {}, last: {}, done: 0, pair: [] };
    balls.forEach(function (b) {
      if (!b.bowler) return;
      var o = b.over - 1, s = (t.spells[b.bowler] = t.spells[b.bowler] || []), v = (t.live[b.bowler] = t.live[b.bowler] || [0, 0, 0]);
      if (o + 1 > t.done) { t.done = o + 1; t.last = {}; }
      if (s[s.length - 1] !== o) s.push(o);
      t.last[b.bowler] = 1;
      v[0]++; v[1] += b.charged; v[2] += b.credit;
      t.pair = b.pair;
    });
    return t;
  }

  function able(t) {
    return Object.keys(t.spells).filter(function (p) { return !t.last[p] && t.spells[p].length < 4; }).sort();
  }

  /* Chance of each bowler starting the next over. OTHER is anyone not used yet. */
  function pick(m, t) {
    var n = t.done;
    if (n < 6 || n >= 20) return null;
    var z = {}, top = -Infinity, sum = 0, out = {};
    able(t).concat("OTHER").forEach(function (p) {
      var used = t.spells[p] || [], rest = used.length ? n - 1 - used[used.length - 1] : 0, ph = m.phases[p] || [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
      var stat = ph[n < 15 ? 1 : 2], total = ph[0][0] + ph[1][0] + ph[2][0], met = [0, 0, 0];
      t.pair.forEach(function (h) { var q = m.pairs[p] && m.pairs[p][h]; if (q) for (var j = 0; j < 3; j++) met[j] += q[j]; });
      var other = p === "OTHER" ? 1 : 0;
      var x = [other, other * (20 - n), other * Object.keys(t.spells).length, used.length, rest === 1 ? 1 : 0, Math.log1p(stat[0]), rest, rest * rest,
        stat[0] / (30 + total), Math.log1p((m.usage[p] && m.usage[p][n]) || 0)]
        .concat(rates(t.live[p] || [0, 0, 0], 12), rates(stat, 100), [Math.log1p(met[0])], rates(met, 30));
      z[p] = x.reduce(function (a, v, i) { return a + ((v - m.mean[i]) / m.scale[i]) * m.beta[i]; }, 0);
      top = Math.max(top, z[p]);
    });
    Object.keys(z).forEach(function (p) { z[p] = Math.exp(z[p] - top); sum += z[p]; });
    Object.keys(z).forEach(function (p) { out[p] = z[p] / sum; });
    return out;
  }

  /* Runs this bowler should cost in over n+1, against an average bowler. */
  function cost(C, p, n) { return (C.cost[p] || C.new)[phase(n)]; }

  /* Cheapest legal way to share the overs left: four each, never two in a row. */
  function plan(C, t) {
    var who = Object.keys(t.spells), left = who.map(function (p) { return 4 - t.spells[p].length; }), memo = {};
    var NEWMAN = who.length; // a bowler not used yet: allowed, at a newcomer's price
    function go(n, prev, left) {
      if (n === 20) return { c: 0, w: [] };
      var key = n + "|" + prev + "|" + left.join("");
      if (memo[key]) return memo[key];
      var best = null;
      for (var i = 0; i <= NEWMAN; i++) {
        if (i !== NEWMAN && (i === prev || left[i] < 1)) continue;
        if (prev === -1 && i !== NEWMAN && t.last[who[i]]) continue;
        var next = left.slice();
        if (i !== NEWMAN) next[i]--;
        var rest = go(n + 1, i, next), c = rest.c + (i === NEWMAN ? C.new[phase(n)] + 0.001 : cost(C, who[i], n));
        if (!best || c < best.c - 1e-9) best = { c: c, w: [i].concat(rest.w) };
      }
      return (memo[key] = best);
    }
    var r = go(t.done, -1, left);
    return { cost: r.c, overs: r.w.map(function (i, k) { return { over: t.done + k + 1, bowler: i === NEWMAN ? "OTHER" : who[i] }; }) };
  }

  /* From the page's ball states to the fields above. */
  function lines(balls) {
    return balls.map(function (b) {
      var gone = b.out && b.gone ? b.gone.id : null;
      return { over: b.over, bowler: b.bowler && b.bowler.id, charged: /bye/.test(b.kind) ? 0 : b.runs, credit: b.out && b.credit ? 1 : 0,
        pair: [b.striker, b.other].filter(function (p) { return p && p.id !== gone; }).map(function (p) { return p.id; }) };
    });
  }

  var api = { tally: tally, able: able, pick: pick, cost: cost, plan: plan, lines: lines, phase: phase };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Captain = api;
})(this);
