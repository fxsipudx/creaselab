/* Browser twin of companion/lite.py. test/curve-parity.js checks they agree. */
(function (root) {
  "use strict";

  function raw(m, innings, n, score, lost, target) {
    var left = 120 - n, level = m.par / m.mean[120][0];
    var expected = level * m.mean[left][lost], spread = level * m.sd[left][lost];
    var z = innings
      ? (target - score - 0.5 - expected) / spread
      : (score + expected - m.par) / Math.hypot(lost < 10 ? spread : 0, level * m.sd[120][0]);
    z = Math.min(6, Math.max(-6, z));
    var t = n / 120, x = [z, z * t, z * t * t, t, lost, lost * t], f = m.fit[innings];
    var v = f.intercept;
    for (var i = 0; i < 6; i++) v += ((x[i] - f.mean[i]) / f.scale[i]) * f.coef[i];
    return 1 / (1 + Math.exp(-v));
  }

  var SPOTS = [-1.593219, -0.967422, -0.589456, -0.282216, 0.0, 0.282216, 0.589456, 0.967422, 1.593219], WIDER = 1.35;
  /* First-innings chance, by asking the chase model about likely totals. */
  function throughChase(m, n, score, lost) {
    if (lost >= 10 || n >= 120) return raw(m, 1, 0, 0, 0, score + 1);
    var level = m.par / m.mean[120][0], mid = score + level * m.mean[120 - n][lost], spread = WIDER * level * m.sd[120 - n][lost];
    return SPOTS.reduce(function (t, s) { return t + raw(m, 1, 0, 0, 0, Math.max(score, mid + s * spread) + 1); }, 0) / SPOTS.length;
  }
  /* After ten overs, shift steadily to the chase model so the break is no jump. */
  function firstInnings(m, n, score, lost) {
    var part = Math.max(0, (n - 60) / 60), own = raw(m, 0, n, score, lost, null);
    return part ? (1 - part) * own + part * throughChase(m, n, score, lost) : own;
  }

  /* Chance the side batting first wins; 0.5 at a tie means a Super Over. */
  function firstWin(m, s) {
    var p = [], w;
    if (s.innings) {
      if (s.score >= s.target) return 0;
      if (s.lost >= 10 || s.n >= 120) return s.score === s.target - 1 ? 0.5 : 1;
    }
    if (!s.innings && (s.lost >= 10 || s.n >= 120)) return throughChase(m, s.n, s.score, s.lost);
    for (w = 0; w <= s.lost; w++) p.push(s.innings ? raw(m, 1, s.n, s.score, w, s.target) : firstInnings(m, s.n, s.score, w));
    if (s.innings) return Math.max.apply(null, p);
    /* Still batting is never worse than being all out for the same score. */
    return Math.max(Math.min.apply(null, p), throughChase(m, s.n, s.score, 10));
  }

  function projected(m, s) {
    return s.lost >= 10 ? s.score : s.score + (m.par / m.mean[120][0]) * m.mean[120 - s.n][s.lost];
  }

  var api = { firstWin: firstWin, projected: projected };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Curve = api;
})(this);
