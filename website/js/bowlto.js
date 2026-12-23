/* Where to bowl fast to the two batters in. Data and exam: docs/research/how-to-bowl.md. */
(function (root) {
  "use strict";
  var NAMES = ["full toss", "yorker", "full", "good length", "short of a good length", "short"];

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

  var api = { read: read, NAMES: NAMES };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.BowlTo = api;
})(this);
