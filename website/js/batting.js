/* Who captains usually send in next, and who suits the moment. choice() mirrors
   batting_brain.choice_p. */
(function (root) {
  "use strict";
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

  /* Net runs over 10 balls in this phase, a dismissal counting 5.5, against the men
     captains usually send here. Passed docs/research/judge.md part 6. It says who
     suits the moment, not who should come in: that failed the same exam. */
  function suits(D, chance, h) {
    var net = {}, mean = 0;
    Object.keys(chance).forEach(function (id) {
      var p = who(D, id), v = [p.r, p.o].map(function (x, t) { var a = (x[0] + x[1] + x[2]) / 3; return D.now[t][0] * a + D.now[t][1] * (x[h] - a); });
      net[id] = 10 * (v[0] - 5.5 * v[1]);
      mean += chance[id] * net[id];
    });
    Object.keys(net).forEach(function (id) { net[id] -= mean; });
    return net;
  }

  var api = { choice: choice, suits: suits, who: who, phase: phase };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Batting = api;
})(this);
