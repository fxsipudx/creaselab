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

  /* Chance the side batting first wins; 0.5 at a tie means a Super Over. */
  function firstWin(m, s) {
    var p = [], w;
    if (s.innings) {
      if (s.score >= s.target) return 0;
      if (s.lost >= 10 || s.n >= 120) return s.score === s.target - 1 ? 0.5 : 1;
    }
    for (w = 0; w <= s.lost; w++) p.push(raw(m, s.innings, s.n, s.score, w, s.target));
    return s.innings ? Math.max.apply(null, p) : Math.min.apply(null, p);
  }

  function projected(m, s) {
    return s.lost >= 10 ? s.score : s.score + (m.par / m.mean[120][0]) * m.mean[120 - s.n][s.lost];
  }

  var api = { firstWin: firstWin, projected: projected };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Curve = api;
})(this);
