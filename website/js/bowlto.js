/* Where to bowl fast to the two batters in. Data and exam: docs/research/how-to-bowl.md. */
(function (root) {
  "use strict";
  var NAMES = ["full toss", "yorker", "full", "good length", "short of a good length", "short"];

  /* Who can bowl the next ball: in the side now, overs left, and not two overs in a row.
     A man in his last over can finish it. Nobody, if a swap was made and we cannot tell who went off. */
  function can(balls, innings, sheet, swap) {
    var men = {}, over = {}, b = balls[balls.length - 1], off = swap && swap.on ? swap.off.id : null, done = b.legal && b.n % 6 === 0;
    if (sheet && sheet.length > 11 && !off) return [];
    (sheet || []).forEach(function (q) { men[q.id] = q; });
    balls.forEach(function (z) {
      if (z.innings !== innings || !z.bowler) return;
      if (!sheet || !sheet.length || men[z.bowler.id]) men[z.bowler.id] = z.bowler;
      (over[z.bowler.id] = over[z.bowler.id] || {})[z.over] = 1;
    });
    return Object.keys(men).filter(function (k) {
      var now = b.innings === innings && b.bowler && b.bowler.id === k;
      return k !== off && (now ? !done : Object.keys(over[k] || {}).length < 4);
    }).map(function (k) { return men[k]; });
  }

  /* One line a batter, and up to two bowlers who bowl the slowest length clearly more than usual.
     null record: not enough balls. `bowlers` are the ones who can still bowl. */
  function read(D, batters, bowlers) {
    return batters.map(function (p) {
      var r = D.bats[p.id], keys = r ? Object.keys(r).map(Number) : [];
      var pick = function (sign) { return keys.filter(function (k) { return r[k] * sign > 0; }).sort(function (a, b) { return Math.abs(r[b]) - Math.abs(r[a]); }); };
      var slow = pick(-1), who = [];
      if (slow.length) who = bowlers.filter(function (q) { return D.bowls[q.id] && D.bowls[q.id][slow[0]] >= 1.15 * D.usual[slow[0]]; })
        .sort(function (a, b) { return D.bowls[b.id][slow[0]] - D.bowls[a.id][slow[0]]; }).slice(0, 2)
        .map(function (q) { return { name: q.name, share: D.bowls[q.id][slow[0]] }; });
      return { name: p.name, known: !!r, slow: slow.map(function (k) { return NAMES[k]; }), strong: pick(1).map(function (k) { return NAMES[k]; }), who: who, usual: slow.length ? D.usual[slow[0]] : null };
    });
  }

  var api = { can: can, read: read, NAMES: NAMES };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.BowlTo = api;
})(this);
