/* website/js/captain.js as it was at commit eb536b5, which parts 1 and 2 were judged on. */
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

  /* Best legal way to share the overs left: four each, never two in a row. One
     solve prices every choice for the next over, including what it leaves for
     later, so using up a good bowler early is charged for.
     The batters and today's form count for the next over only. */
  function solve(C, t, value, form, extra) {
    var who = Object.keys(t.spells), NEWMAN, left, memo = {}, start = t.done, prices = [];
    if (extra && who.indexOf(extra) < 0) who.push(extra);
    NEWMAN = who.length; // a bowler not used yet: allowed, at a newcomer's price
    left = who.map(function (p) { return 4 - (t.spells[p] || []).length; });
    for (var i = 0; i <= NEWMAN; i++) {
      var id = i === NEWMAN ? "" : who[i], row = [];
      for (var n = start; n < 20; n++) row.push(price(C, id, n, value, n === start ? t.pair : null, n === start && form ? form[id] : null) + (i === NEWMAN ? 0.001 : 0));
      prices.push(row);
    }
    /* code packs the overs left, base five; the over number follows from it and `free`. */
    var power = who.map(function (_, i) { return Math.pow(5, i); }), code0 = left.reduce(function (s, x, i) { return s + x * power[i]; }, 0);
    function go(n, prev, code) {
      if (n === 20) return 0;
      var key = (code * 16 + prev) * 21 + n, found = memo[key];
      if (found !== undefined) return found[0];
      var cost = Infinity, pick = NEWMAN;
      for (var i = 0; i <= NEWMAN; i++) {
        if (i !== NEWMAN && (i === prev || Math.floor(code / power[i]) % 5 < 1)) continue;
        var c = prices[i][n - start] + go(n + 1, i, i === NEWMAN ? code : code - power[i]);
        if (c < cost - 1e-9) { cost = c; pick = i; }
      }
      memo[key] = [cost, pick];
      return cost;
    }
    function name(i) { return i === NEWMAN ? "OTHER" : who[i]; }
    var each = {}, first = null;
    for (i = 0; i <= NEWMAN; i++) {
      if (i !== NEWMAN && (left[i] < 1 || t.last[who[i]])) continue;
      var c = prices[i][0] + go(start + 1, i, i === NEWMAN ? code0 : code0 - power[i]);
      each[name(i)] = c;
      if (first === null || c < each[name(first)] - 1e-9) first = i;
    }
    var overs = [{ over: start + 1, bowler: name(first) }], prev = first, code = first === NEWMAN ? code0 : code0 - power[first];
    for (n = start + 1; n < 20; n++) {
      go(n, prev, code);
      prev = memo[(code * 16 + prev) * 21 + n][1];
      if (prev !== NEWMAN) code -= power[prev];
      overs.push({ over: n + 1, bowler: name(prev) });
    }
    return { cost: each[name(first)], overs: overs, best: name(first), miss: function (id) { return each[id] - each[name(first)]; } };
  }

  /* From the page's ball states to the fields above. */
  function lines(balls) {
    return balls.map(function (b) {
      var gone = b.out && b.gone ? b.gone.id : null;
      return { over: b.over, bowler: b.bowler && b.bowler.id, charged: /bye/.test(b.kind) ? 0 : b.runs, credit: b.out && b.credit ? 1 : 0,
        pair: [b.striker, b.other].filter(function (p) { return p && p.id !== gone; }).map(function (p) { return p.id; }) };
    });
  }

  var api = { tally: tally, able: able, pick: pick, effect: effect, odds: odds, today: today, worth: worth, price: price, solve: solve, lines: lines, phase: phase };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Captain = api;
})(this);
