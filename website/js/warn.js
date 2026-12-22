/* Is the next over riskier than usual for a wicket? First innings only: it is not judged
   for chases. inputs() and gap() mirror companion/warn.py. Tested in docs/research/warnings.md. */
(function (root) {
  "use strict";
  function inputs(a) {
    var n = a.n, t = n / 20, f = a.faced, b = a.batters;
    return [a.league === "bbl", t, t * t, n < 6, n >= 15, (a.score - a.par * Math.pow(t, 1.1)) / 20, a.lost / 5, a.lost / 5 * t, a.last[0] / 10, a.last[1],
      Math.log1p(Math.min(f[0], f[1])), Math.log1p(Math.max(f[0], f[1])), (f[0] < 6) + (f[1] < 6), Math.log1p(Math.min(a.since, 60)), a.empty, (b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2].map(Number);
  }
  function gap(D, a) {
    return inputs(a).reduce(function (s, v, i) { return s + (v - D.mean[i]) / D.scale[i] * D.beta[i]; }, D.base) - D.usual[a.league][a.n];
  }

  /* The match as it stood when the last over ended, or null when there is nothing to say. */
  function moment(B, league, d, sheet) {
    var balls = d.balls.filter(function (b) { return !b.innings; }), i, k = -1, since = 99, seen = {}, from = { score: 0, lost: 0 };
    for (i = 0; i < balls.length; i++) if (balls[i].legal && balls[i].n % 6 === 0) k = i;
    if (k < 0) return null;
    var e = balls[k], n = e.n / 6;
    if (n > 18 || e.lost >= 10 || balls.length && balls[balls.length - 1].lost > e.lost) return null; /* it has come already */
    for (i = 0; i <= k; i++) {
      var b = balls[i];
      since = b.out ? 0 : since + b.legal;
      if (b.n <= e.n - 6 && b.over < e.over) from = b;
      [b.striker, b.other].forEach(function (p) { if (p) seen[p.id] = 1; });
    }
    var left = [e.striker, e.other].filter(function (p) { return p && !(e.out && e.gone && p.id === e.gone.id); });
    var who = function (id) { return B.players[id] || B.fresh; }, h = n < 6 ? 0 : n < 15 ? 1 : 2;
    var next = (sheet || []).filter(function (p) { return !seen[p.id]; }).sort(function (p, q) { return who(p.id).pos - who(q.id).pos; });
    var men = left.concat(next.slice(0, 2 - left.length));
    while (men.length < 2) men.push({ id: null });
    return {
      league: league, n: n, score: e.score, lost: e.lost, par: d.model.par, last: [e.score - from.score, e.lost - from.lost], since: since, empty: left.length < 2,
      faced: [0, 1].map(function (j) { return left[j] ? left[j].faced || 0 : 0; }), batters: men.map(function (p) { return [who(p.id).r[h], who(p.id).o[h]]; })
    };
  }

  function word(D, g) { return g > D.high ? "higher" : g < D.low ? "lower" : "usual"; }

  /* Only reasons that are plainly true and push the way the warning points. */
  function why(D, a, w) {
    var up = w === "higher", x = inputs(a), o = x.length - 1, push = (x[o] - D.outs[a.n]) / D.scale[o] * D.beta[o], say = [], low = Math.min(a.faced[0], a.faced[1]);
    if (up && push > 0.08) say.push("These two get out more often than most.");
    if (!up && push < -0.08) say.push("These two get out less often than most.");
    if (up && low >= 12) say.push("Both have had time to settle, and that is when more wickets fall.");
    if (!up && low < 6) say.push("A new batter is in, and they usually start carefully.");
    return say.join(" ");
  }

  function read(D, B, league, d, sheet) {
    if (D.leagues.indexOf(league) < 0) return null;
    var a = moment(B, league, d, sheet);
    if (!a) return null;
    var w = word(D, gap(D, a));
    return { over: a.n + 1, word: w, why: w === "usual" ? "" : why(D, a, w) };
  }

  var api = { inputs: inputs, gap: gap, moment: moment, word: word, why: why, read: read };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Warn = api;
})(this);
