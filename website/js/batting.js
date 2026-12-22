/* Who comes in next, who should, and what a wicket is worth. choice() mirrors
   batting_brain.choice_p; the order is judged by playing out the innings. */
(function (root) {
  "use strict";
  var SIMS = 1500;
  function phase(ball) { return ball < 36 ? 0 : ball < 90 ? 1 : 2; }
  function who(D, id) { return D.players[id] || D.fresh; }

  /* Chance of each man being sent in, from past captains. */
  function choice(D, pool, s) {
    var h = s.h, list = pool.map(function (id) { return { id: id, p: who(D, id) }; });
    var order = list.slice().sort(function (a, b) { return a.p.pos - b.p.pos; }), low = order[0].p.pos;
    var z = list.map(function (o) {
      var rank = order.indexOf(o), r = o.p.r[h], net = r - 5.5 * o.p.o[h], x = [rank === 0, rank === 1, Math.min(rank, 5), Math.abs(o.p.pos - (s.lost + 2)), o.p.pos - low], p;
      for (p = 0; p < 3; p++) x.push(p === h ? net : 0);
      for (p = 0; p < 3; p++) x.push(p === h ? r : 0);
      var mix = o.p.h !== s.mate;
      x.push(mix, mix && h === 1, rank === 0 && h === 2, h === 2 ? Math.min(rank, 5) : 0, h === 0 ? Math.max(0, 7.5 - o.p.pos) : 0);
      return x.reduce(function (a, v, i) { return a + Number(v) * D.beta[i]; }, 0);
    });
    var top = Math.max.apply(null, z), e = z.map(function (v) { return Math.exp(v - top); }), sum = e.reduce(function (a, b) { return a + b; }, 0), out = {};
    list.forEach(function (o, i) { out[o.id] = e[i] / sum; });
    return out;
  }

  /* The same luck for every candidate, so they differ only by who they are. */
  var luck = null;
  function dice() {
    if (luck) return luck;
    var seed = 20261222;
    luck = new Float32Array(SIMS * 240);
    for (var i = 0; i < luck.length; i++) {
      seed = (seed + 0x6D2B79F5) | 0;
      var t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      luck[i] = ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    }
    return luck;
  }

  /* Expected runs from ball n to the end with this batting order. `mate` has faced
     some balls already. Only dismissals are random; runs are averages. */
  function runs(D, league, n, mate, faced, order) {
    var L = dice(), base = D.base[league], total = 0, men = [mate].concat(order).map(function (id) {
      var p = who(D, id);
      return [0, 1, 2].map(function (h) {
        return D.faced.map(function (_, k) {
          return [base[0][h] + D.w[0][h] * p.r[h] + D.shape[0][h][k], Math.max(0.005, base[1][h] + D.w[1][h] * p.o[h] + D.shape[1][h][k])];
        });
      });
    }), step = [];
    for (var f = 0, k = 0; f < 130; f++) { while (k + 1 < D.faced.length && f + 1 >= D.faced[k + 1]) k++; step.push(k); }
    for (var s = 0; s < SIMS; s++) {
      var a = 0, b = 1, fa = faced, fb = 0, next = 2;
      for (var ball = n; ball < 120; ball++) {
        var u = L[s * 240 + ball * 2], turn = L[s * 240 + ball * 2 + 1] < 0.5, i = turn ? a : b, q = men[i][phase(ball)][step[Math.min(129, turn ? fa : fb)]];
        total += q[0];
        if (turn) fa++; else fb++;
        if (u < q[1]) {
          if (next >= men.length) break;
          if (turn) { a = next++; fa = 0; } else { b = next++; fb = 0; }
        }
      }
    }
    return total / SIMS;
  }

  /* Each candidate now, the rest in their usual order. Tail-enders are not tried
     while proper batters remain. */
  function solve(D, league, n, mate, faced, pool) {
    var usual = pool.slice().sort(function (a, b) { return who(D, a).pos - who(D, b).pos; });
    var rows = usual.slice(0, 5).map(function (id) {
      return { id: id, runs: runs(D, league, n, mate, faced, [id].concat(usual.filter(function (x) { return x !== id; }))) };
    }).sort(function (a, b) { return b.runs - a.runs; });
    rows.forEach(function (r) { r.miss = rows[0].runs - r.runs; });
    return rows;
  }

  var api = { choice: choice, solve: solve, runs: runs, who: who, phase: phase };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Batting = api;
})(this);
