/* Who will the captain pick, and who suits the next over. Sharing out the overs left
   failed its test, so it is not here: see judge/planner.js.
   pick() mirrors tactical_artifact.probabilities; test/captain.js checks it. */
(function (root) {
  "use strict";
  function phase(n) { return n < 6 ? 0 : n < 15 ? 1 : 2; } // n overs already done
  function rates(t, prior) { return [(t[1] - 1.35 * t[0]) / (t[0] + prior), (t[2] - 0.05 * t[0]) / (t[0] + prior)]; }

  /* One pass over the innings: overs bowled, figures and the pair at the crease. */
  function tally(balls) {
    var t = { spells: {}, live: {}, last: {}, gone: {}, done: 0, pair: [] }; // gone: swapped off, set by the caller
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
    return Object.keys(t.spells).filter(function (p) { return !t.last[p] && !(t.gone && t.gone[p]) && t.spells[p].length < 4; }).sort();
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

  /* The same for overs 1-6, over the whole team sheet: companion/early.py. Only for
     leagues that passed part 8 of the judge. Each man's `e` is near-counts for overs
     1-6, his last 40 overs, usual overs a match, and his rating. */
  function opening(C, m, t, squad) {
    var n = t.done, out = {}, z = {}, top = -Infinity, sum = 0;
    if (!m.early || n > 5 || !squad) return null;
    squad.concat(Object.keys(t.spells)).forEach(function (p) {
      if (t.last[p] || (t.gone && t.gone[p]) || p in z) return;
      var r = (C.players[p] || {}).e || [0, 0, 0, 0, 0, 0, 0, 0, C.fresh.wr - 5.5 * C.fresh.eo], s = t.spells[p] || [], used = s.length, no = used ? 0 : 1, hab = Math.log((r[n] + 0.3) / (r[6] + 6));
      var x = [hab, n === 0 ? hab : 0, n >= 4 ? hab : 0, used ? hab : 0, no, no * n / 6, used, used * n / 6, used && s[used - 1] === n - 2 ? 1 : 0, r[8], r[6] / 40, r[6] < 6 ? 1 : 0, r[7], r[7] * no];
      z[p] = x.reduce(function (a, v, i) { return a + ((v - m.early.mean[i]) / m.early.scale[i]) * m.early.beta[i]; }, 0);
      top = Math.max(top, z[p]);
    });
    Object.keys(z).forEach(function (p) { z[p] = Math.exp(z[p] - top); sum += z[p]; });
    Object.keys(z).forEach(function (p) { out[p] = z[p] / sum; });
    return out;
  }

  function mean(a) { return a.length ? a.reduce(function (x, y) { return x + y; }, 0) / a.length : 0; }

  /* This bowler in over n+1 against an average one: runs, and lift in the log-odds
     of a wicket. `pair` and `live` may be left out for overs still to come. */
  function effect(C, id, n, pair, live) {
    var h = phase(n), b = C.players[id] || {}, known = !!b.wr, wr = known ? b.wr[h] : C.fresh.wr, eo = known ? b.eo[h] : C.fresh.eo, x = [], m = [];
    if (known) (pair || []).forEach(function (p) {
      var q = C.players[p] || { h: 0 }, spin = b.k >= 2 ? 1 : 0, typed = b.k !== null && b.k !== undefined;
      var tr = typed ? C.kind.r[b.k] : [[0, 0, 0], [0, 0, 0]], to = typed ? C.kind.o[b.k] : [[0, 0, 0], [0, 0, 0]], br = q.br || [0, 0], bo = q.bo || [0, 0];
      x.push(typed ? tr[q.h][h] - 0.7 * tr[0][h] - 0.3 * tr[1][h] + br[spin] - 0.6 * br[0] - 0.4 * br[1] + b.hr[q.h] - 0.7 * b.hr[0] - 0.3 * b.hr[1] : 0);
      m.push(to[q.h][h] + (typed ? bo[spin] : 0) + b.ho[q.h]);
    });
    return {
      known: known,
      runs: C.run.wr[h] * (wr - C.usual.wr[h]) + C.run.x * mean(x) + (live ? C.run.d * live[1] / (live[0] + 24) : 0),
      match: C.run.x * mean(x), today: live ? C.run.d * live[1] / (live[0] + 24) : 0,
      lift: C.out.eo[h] * (eo - C.usual.eo[h]) + (m.length ? C.out.mo[h] * (mean(m) - C.usual.mo[h]) : 0)
    };
  }
  function odds(p, lift) { var z = Math.log(p / (1 - p)) + lift; return 1 / (1 + Math.exp(-z)); }

  /* Runs above expectation this innings, per bowler: today's form. */
  function today(C, balls) {
    var o = {};
    balls.forEach(function (b) {
      if (!b.bowler) return;
      var h = phase(b.over - 1), p = C.players[b.bowler], v = (o[b.bowler] = o[b.bowler] || [0, 0]);
      v[0]++; v[1] += b.charged - C.today[h] - (p && p.wr ? p.wr[h] : C.fresh.wr);
    });
    return o;
  }

  /* How many runs a wicket is worth right now, from the win model. */
  function worth(Curve, model, s) {
    var f = function (score, lost) { var p = Curve.firstWin(model, { innings: s.innings, n: s.n, score: score, lost: lost, target: s.target }); return s.innings ? p : 1 - p; };
    if (s.lost >= 9 || (s.innings && s.target - s.score < 4)) return 8;
    var now = f(s.score, s.lost), run = (now - f(s.score + 2, s.lost)) / 2, out = f(s.score, s.lost + 1) - now;
    return run > 1e-6 ? Math.max(2, Math.min(15, out / run)) : 8;
  }

  /* Price of one over in runs, with the wicket chance paid back at its worth. */
  function price(C, id, n, value, pair, live) {
    var e = effect(C, id, n, pair, live), h = phase(n);
    return e.runs - (value || 0) * (odds(C.wicket[h], e.lift) - C.wicket[h]);
  }

  /* Runs this over against an average bowler, a wicket counting 5.5. This number
     passed docs/research/judge.md. An extra charge for unused men was dropped: it did
     not show up in the Big Bash (part 8). */
  function cost(C, t, id, live) { return price(C, id, t.done, 5.5, t.pair, live); }

  /* The men on the team sheet not used yet who have a bowling record. */
  function unused(C, t, squad) {
    return (squad || []).filter(function (p, i) { var b = C.players[p]; return squad.indexOf(p) === i && !t.spells[p] && b && b.wr && b.cap !== 0; });
  }

  /* pick(), with the chance of someone new shared among the unused men by how much
     each usually bowls. Without a team sheet OTHER stays as it is. */
  function chances(C, m, t, squad) {
    if (t.done < 6) return opening(C, m, t, squad);
    var p = pick(m, t), men = p && squad ? squad.filter(function (id, i) { var b = C.players[id]; return squad.indexOf(id) === i && !t.spells[id] && b && (b.wr || b.w); }) : [];
    if (!men.length) return p;
    var load = function (id) { return (C.players[id].w || 0) + 0.05; }, sum = men.reduce(function (a, id) { return a + load(id); }, 0);
    men.forEach(function (id) { p[id] = p.OTHER * load(id) / sum; });
    delete p.OTHER;
    return p;
  }

  /* The rows of the bowling table. Men who can bowl but almost never do are left out,
     and their chance is kept as one last row so the column still adds up. `bench` is the
     chance that a man not on the sheet yet comes on and bowls it. */
  function board(C, m, t, squad, form, now, bench) {
    var p = chances(C, m, t, squad), known = function (id) { return !!(C.players[id] || {}).wr; }, rest = 0, rows = [];
    if (!p) return null;
    if (bench) { Object.keys(p).forEach(function (id) { p[id] *= 1 - bench; }); rest = bench; }
    Object.keys(p).forEach(function (id) {
      var b = C.players[id] || {};
      if (id === "OTHER" || (!t.spells[id] && id !== now && !b.cap)) { rest += p[id]; return; }
      rows.push({ id: id, known: known(id), now: known(id) ? cost(C, t, id, form && form[id]) : 0, chance: p[id] });
    });
    rows.sort(function (x, y) { return y.known - x.known || x.now - y.now || y.chance - x.chance; });
    if (rest > 0) rows.push({ id: "OTHER", known: false, now: 0, chance: rest });
    return rows;
  }

  /* From the page's ball states to the fields above. */
  function lines(balls) {
    return balls.map(function (b) {
      var gone = b.out && b.gone ? b.gone.id : null;
      return { over: b.over, bowler: b.bowler && b.bowler.id, charged: /bye/.test(b.kind) ? 0 : b.runs, credit: b.out && b.credit ? 1 : 0,
        pair: [b.striker, b.other].filter(function (p) { return p && p.id !== gone; }).map(function (p) { return p.id; }) };
    });
  }

  var api = { tally: tally, able: able, pick: pick, effect: effect, odds: odds, today: today, worth: worth, price: price, now: cost, chances: chances, board: board, unused: unused, lines: lines, phase: phase };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Captain = api;
})(this);
