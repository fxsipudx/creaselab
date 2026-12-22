/* Browser port of scoreboard_artifact.predict, tactics.leverage and
   tactical_stats.summarize. test/parity.js checks it against the Python. */
(function (root) {
  "use strict";
  var POINTS = ["first6", "first10", "first15", "break", "chase6", "chase10", "chase15"];
  var Z = 1.959963984540054;

  function defend(E, n, score, lost, target) {
    var left = 120 - 6 * n;
    var remaining = E.table[left][lost];
    var margin = target - 1 - score - remaining;
    var rate = (target - score) / left;
    var v = [1, margin, margin / Math.sqrt(left), remaining, lost, lost * lost,
      rate, rate * lost, score, target - 1 - E.table[120][0]];
    var at = 10 * (1 + POINTS.indexOf("chase" + n));
    var z = E.intercept;
    for (var i = 0; i < 80; i++) {
      var x = i < 10 ? v[i] : i >= at && i < at + 10 ? v[i - at] : 0;
      z += ((x - E.mean[i]) / E.scale[i]) * E.coef[i];
    }
    return 1 / (1 + Math.exp(-z));
  }

  function leverage(E, s) {
    if ([6, 10, 15].indexOf(s.completed) < 0) return null;
    var d = defend(E, s.completed, s.score, s.wickets, s.target);
    var tie = s.target - s.score === 1 && s.wickets === 9;
    var w = tie ? null : s.wickets === 9 ? 1 : defend(E, s.completed, s.score, s.wickets + 1, s.target);
    var r = s.score + 1 >= s.target ? 0 : defend(E, s.completed, s.score + 1, s.wickets, s.target);
    var run = s.score + 1 >= s.target ? d : d - r;
    return {
      chasing: 1 - d,
      afterWicket: tie ? null : 1 - w,
      afterRun: 1 - r,
      extraWicketDefenderPp: tie ? null : 100 * (w - d),
      extraRunChaserPp: 100 * run
    };
  }

  function rate(k, n) {
    if (!n) return { count: 0, matches: 0, low: null, high: null };
    var p = k / n;
    var c = (k + Z * Z / 2) / (n + Z * Z);
    var h = Z * Math.sqrt(n * p * (1 - p) + Z * Z / 4) / (n + Z * Z);
    return { count: k, matches: n, low: k ? c - h : 0, high: k === n ? 1 : c + h };
  }

  function evidence(E, s) {
    var need = s.target - s.score;
    var rows = E.index[s.completed].filter(function (r) {
      return Math.abs(r[0] - s.wickets) <= 1 && Math.abs(r[1] - need) <= 20 - s.completed;
    });
    function count(f) { return rows.filter(f).length; }
    var runs = rows.map(function (r) { return r[2]; }).sort(function (a, b) { return a - b; });
    var m = runs.length >> 1;
    var settled = count(function (r) { return r[5] >= 0; });
    return {
      matches: rows.length,
      medianRuns: rows.length ? (runs.length % 2 ? runs[m] : (runs[m - 1] + runs[m]) / 2) : null,
      metPace: rate(count(function (r) { return r[4]; }), rows.length),
      metPaceNoLoss: rate(count(function (r) { return r[4] && !r[3]; }), rows.length),
      wicket: rate(count(function (r) { return r[3]; }), rows.length),
      won: rate(count(function (r) { return r[5] === 1; }), settled)
    };
  }

  var api = { leverage: leverage, evidence: evidence };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Engine = api;
})(this);
