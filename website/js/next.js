/* The next six balls: turns the ball list into what the brain reads (judge/six_table.py), and says
   what it thinks and why. The sums are in six.js. Tested in docs/research/next-six.md. */
(function (root) {
  "use strict";
  var node = typeof module !== "undefined" && module.exports;
  var Six = node ? require("./six.js") : root.Six, Warn = node ? require("./warn.js") : root.Warn;
  var FRESH = { bat: [-0.12, 0.012], bowl: [0.06, -0.004] }; /* a man with no record: over_brain.NEW */
  function phase(over) { return over < 6 ? 0 : over < 15 ? 1 : 2; }
  function mean(v) { return v.length ? v.reduce(function (s, x) { return s + x; }, 0) / v.length : 0; }

  /* Ratings of one man in phase h: [runs, wickets]. */
  function bat(M, id, h) { var p = M.men[id]; return p && p[2] ? [p[2][h] / 1e4, p[2][3 + h] / 1e5] : FRESH.bat; }
  function bowl(M, id, h, style) { var p = M.men[id], s = style ? 6 : 0; return p && p[3] ? [p[3][s + h] / 1e4, p[3][s + 3 + h] / 1e5] : FRESH.bowl; }
  /* This bowler to these batters: hand, and pace or spin. t is 0 for runs, 1 for wickets. */
  function matchup(M, pair, who, h, t) {
    var w = M.men[who], sort = w ? w[1] : -1, unit = t ? 1e5 : 1e4, v = [], u = [];
    var bh = w && w[3] ? [w[3][12 + 2 * t] / unit, w[3][13 + 2 * t] / unit] : [0, 0];
    pair.forEach(function (id) {
      var p = M.men[id], hand = p ? p[0] : 0, bk = p && p[2] ? [p[2][6 + 2 * t] / unit, p[2][7 + 2 * t] / unit] : [0, 0], spin = sort >= 2 ? 1 : 0;
      if (sort < 0) return v.push(bh[hand]);
      var k = [M.kind[t][sort][0][h], M.kind[t][sort][1][h]];
      v.push(k[hand] + bk[spin] + bh[hand]);
      u.push(k[hand] - 0.7 * k[0] - 0.3 * k[1] + bk[spin] - 0.6 * bk[0] - 0.4 * bk[1] + bh[hand] - 0.7 * bh[0] - 0.3 * bh[1]);
    });
    return [mean(v), mean(u)];
  }

  /* What is known before the next ball. `balls` are this innings' only; `target` is null in the first. */
  function state(M, league, par, balls, target) {
    var past = [], at = [], since = 0, lost = 0, faced = {}, runs = {}, spell = {}, free = 0, ends = [null, null];
    balls.forEach(function (b) {
      var wk = b.lost - lost, wide = !b.legal && !/no.?ball/i.test(b.kind + " " + b.text), o = b.over - 1, ran = b.runs - (b.legal ? 0 : 1), me = b.striker && b.striker.id, mate = b.other && b.other.id;
      lost = b.lost;
      if (b.legal) at.push(past.length);
      past.push({ over: o, runs: b.runs, wk: wk, legal: b.legal });
      since = wk ? 0 : since + (b.legal ? 1 : 0);
      if (!wide && me) { faced[me] = (faced[me] || 0) + 1; runs[me] = (runs[me] || 0) + b.batRuns; }
      if (b.bowler) (spell[b.bowler.id] = spell[b.bowler.id] || {})[o] = 1;
      free = !b.legal && !wide || free && !b.legal ? 1 : 0;
      ends = ran % 2 ? [mate, me] : [me, mate];
      if (b.out && b.gone) ends = ends.map(function (p) { return p === b.gone.id ? null : p; });
      if (b.legal && b.n % 6 === 0) ends.reverse();
    });
    var last = balls[balls.length - 1], n = last ? last.n : 0, over = Math.floor(n / 6), done = !last || last.legal && n % 6 === 0, h = phase(over);
    var inOver = done ? 0 : n - 6 * over, left = Math.max(1, 120 - n), score = last ? last.score : 0, need = target ? target - score : 0;
    var window = function (k) { return at.length >= k ? past.slice(at[at.length - k]) : past; }, sum = function (w, f) { return w.reduce(function (s, d) { return s + d[f]; }, 0); };
    var who = last && last.bowler ? last.bowler.id : null, six = window(6), twelve = window(12);
    var pool = !last ? [] : !done ? [who] : Object.keys(spell).filter(function (p) { return p !== who && Object.keys(spell[p]).length < 4; });
    var pair = ends.filter(Boolean), me = ends[0], mate = ends[1], a = me ? bat(M, me, h) : FRESH.bat, b = mate ? bat(M, mate, h) : FRESH.bat;
    var bowlers = function (style, t) { return pool.length ? mean(pool.map(function (p) { return bowl(M, p, h, style)[t]; })) : FRESH.bowl[t]; };
    var r = done ? [0, 0] : matchup(M, pair, who, h, 0), o = done ? [0, 0] : matchup(M, pair, who, h, 1);
    return { x: {
      league: league === "bbl" ? 1 : 0, innings: target ? 1 : 0, legal_bowled: n, over_balls: inOver, score: score, wickets: lost, par: par, runs_needed: need, req_rate: target ? 6 * need / left : 0,
      legal_left: left, runs_l6: sum(six, "runs"), wkts_l6: sum(six, "wk"), runs_l12: sum(twelve, "runs"), wkts_l12: sum(twelve, "wk"), free_hit: free,
      str_faced: me ? faced[me] || 0 : 0, str_runs: me ? runs[me] || 0 : 0, non_faced: mate ? faced[mate] || 0 : 0, non_runs: mate ? runs[mate] || 0 : 0,
      since_wkt: since, new_batter_unknown: me && mate ? 0 : 1, striker_known: me ? 1 : 0, partner_known: mate ? 1 : 0,
      str_bat_runs: a[0], str_bat_out: a[1], non_bat_runs: b[0], non_bat_out: b[1], bowl_runs: bowlers(0, 0), bowl_out: bowlers(0, 1), bowl_runs_m: bowlers(1, 0), bowl_out_m: bowlers(1, 1),
      match_runs: r[0], match_out: o[0], special_runs: r[1], special_out: o[1], over_begun: done ? 0 : 1, bowlers_averaged: pool.length
    }, striker: me, partner: mate, bowler: done ? null : who };
  }

  /* The 16 kinds of ball the brain knows, as the seven the page names. */
  var NAMES = ["Dot ball", "One", "Two or three", "Four", "Six", "Wicket", "Wide or no-ball"], TO = [0, 1, 2, 2, 3, 4, 5, 5, 6, 6, 6, 6, 6, 6, 5, 5];
  function seven(p) { var v = [0, 0, 0, 0, 0, 0, 0]; p.forEach(function (x, i) { v[TO[i]] += x; }); return v; }
  function big(p) { return p[3] + p[4] + p[8] + p[9]; }
  function wicket(p) { return p[5] + p[6] + p[7] + p[8] + p[9]; }

  /* In the first six overs, lean the chances towards more or fewer runs by as much as the last 100 matches of this
     league ran ahead of the brain (judge/six_start.py). Wickets are left out of it. */
  function lean(tilts, x, p) {
    if (x.legal_bowled >= 36) return p;
    var t = tilts[x.league][x.innings][x.legal_bowled < 12 ? 0 : 1], tot = 0;
    var q = p.map(function (v, i) { v *= Math.exp(t * (i % 5)); tot += v; return v; });
    return q.map(function (v) { return v / tot; });
  }

  /* What pushes the forecast away from an ordinary moment. That moment is a real one from a past match at the same
     ball, picked so that the brain's answer for it is close to what is usual. The parts go in one at a time, in one
     order and then the reverse, and each gets its average move. "rest" is the gap that is left, so all of it adds up
     to the difference the page shows. */
  var PARTS = {
    batters: ["str_bat_runs", "str_bat_out", "non_bat_runs", "non_bat_out"],
    bowler: ["bowl_runs", "bowl_out", "bowl_runs_m", "bowl_out_m", "match_runs", "match_out", "special_runs", "special_out", "over_begun", "bowlers_averaged"],
    settled: ["str_faced", "str_runs", "non_faced", "non_runs", "since_wkt", "new_batter_unknown", "striker_known", "partner_known"],
    match: ["score", "wickets", "runs_needed", "req_rate", "runs_l6", "wkts_l6", "runs_l12", "wkts_l12", "free_hit"],
    season: ["par"]
  };
  function pushes(D, U, x, now, usual, leant) {
    var row = U.typical[2 * x.league + x.innings][x.legal_bowled], base = Object.assign({}, x), keys = Object.keys(PARTS), out = {};
    keys.forEach(function (k) {
      out[k] = { part: k, big: 0, wicket: 0 };
      PARTS[k].forEach(function (c) { base[c] = row[U.cols.indexOf(c)]; });
    });
    var start = Six.predict(D, base).six;
    [keys, keys.slice().reverse()].forEach(function (order) {
      var y = Object.assign({}, base), was = start;
      order.forEach(function (k, i) {
        PARTS[k].forEach(function (c) { y[c] = x[c]; });
        var p = i === order.length - 1 ? now : Six.predict(D, y).six;
        out[k].big += (big(p) - big(was)) / 2; out[k].wicket += (wicket(p) - wicket(was)) / 2; was = p;
      });
    });
    out.season.big += big(leant) - big(now); out.season.wicket += wicket(leant) - wicket(now); /* the lean is about scoring lately */
    return keys.map(function (k) { return out[k]; }).concat({ part: "rest", big: big(start) - big(usual), wicket: wicket(start) - wicket(usual) });
  }

  /* The batting side's (or anyone's) win chance after each of the seven, averaged over every way it can happen:
     a wicket may be a run out with a run taken, a no-ball may go for six. win(legal, runs, out) gives one of them. */
  function after(D, ball, win) {
    var sum = [0, 0, 0, 0, 0, 0, 0], all = [0, 0, 0, 0, 0, 0, 0];
    D.chain.V.forEach(function (v) {
      var k = TO[v[0]], w = ball[v[0]] * v[8];
      all[k] += w; sum[k] += w * win(v[2], v[1], v[5]);
    });
    return sum.map(function (s, k) { return s / all[k]; });
  }

  /* The forecast before the next ball, or null when there is nothing honest to say. */
  function read(D, M, U, league, d, why) {
    if (!d.model || d.why) return null;
    var now = d.now, chase = now.innings, all = d.balls, one = all.filter(function (b) { return !b.innings; }), balls = all.filter(function (b) { return b.innings === chase; });
    if (!Warn.whole(one) || !Warn.whole(balls) || now.n >= 120 || now.lost >= 10 || (!chase && d.closed) || (chase && now.score >= now.target)) return null;
    var s = state(M, league, d.model.par, balls, chase ? now.target : null), x = s.x, p = Six.predict(D, x), six = lean(M.tilt.page, x, p.six), next = Six.ball(D, x), k = 2 * x.league + x.innings, usual = U.chances[k][x.legal_bowled];
    return Object.assign(s, {
      left: Math.min(6, x.legal_left), six: six, over: p.over, ball: seven(next), kinds: next, big: big(six), wicket: wicket(six),
      usual: { six: usual, ball: U.ball[k][x.legal_bowled], big: big(usual), wicket: wicket(usual) },
      pushes: why === false ? [] : pushes(D, U, x, p.six, usual, six)
    });
  }

  /* One plain sentence on why a figure is where it is. `key` is big or wicket; `who` names the bowler. What is not
     named is counted under "other things", so the figures always add up to the gap from usual (give or take rounding). */
  function because(r, key, who) {
    var pick = function (k) { return r.pushes.filter(function (p) { return p.part === k; })[0] || { big: 0, wicket: 0 }; };
    var name = { batters: "these two batters", bowler: r.x.over_begun ? (who || "the bowler") + " bowling to them" : "who is left to bowl", settled: "how long they have been in", match: "the score and wickets", season: "how " + (pick("season").big < 0 ? "low" : "high") + " teams are scoring lately" };
    var all = r.pushes.filter(function (p) { return p.part !== "rest"; }), a = pick("batters"), b = pick("settled"), gone = 0;
    all.concat(pick("rest")).forEach(function (p) { gone += p[key]; });
    if (!r.x.legal_bowled && !r.x.over_begun) { /* nobody has faced a ball: there is only the target and today's scoring */
      name.match = "the target"; name.settled = "nobody being in yet";
      if (!r.x.innings) return "Nobody has faced a ball yet. This goes by how teams are scoring lately.";
      all = all.filter(function (p) { return p.part === "match" || p.part === "season"; });
    } else if (r.x.new_batter_unknown) { /* one man is still to come, so there are not two batters to talk about */
      all = all.filter(function (p) { return p.part !== "batters" && p.part !== "settled"; }).concat({ part: "settled", big: a.big + b.big, wicket: a.wicket + b.wicket });
      name.settled = r.x.wickets ? "a new batter coming in" : "one batter yet to face";
      if (r.x.over_begun) name.bowler = (who || "the bowler") + "’s bowling";
    }
    var v = all.filter(function (p) { return Math.abs(p[key]) >= 0.015; }).sort(function (a, b) { return Math.abs(b[key]) - Math.abs(a[key]); }).slice(0, 3);
    v.forEach(function (p) { gone -= p[key]; });
    v = v.map(function (p) { return { say: name[p.part], move: p[key] }; });
    if (Math.abs(gone) >= 0.015) v.push({ say: v.length ? "other things" : "several small things", move: gone });
    var side = function (up) { return v.filter(function (p) { return p.move > 0 === up; }).map(function (p) { return p.say + " (" + (up ? "+" : "−") + Math.round(100 * Math.abs(p.move)) + ")"; }).join(", "); };
    var up = side(true), down = side(false);
    return !up && !down ? "Nothing here moves it much from the usual." : (up ? "Pushing it up: " + up + "." : "") + (up && down ? " " : "") + (down ? "Holding it down: " + down + "." : "");
  }

  /* Who the forecast knows about. */
  function known(r) {
    var x = r.x, not = [!x.striker_known && !x.partner_known ? "the batters" : x.new_batter_unknown ? "one batter" : "", x.over_begun ? "" : "who bowls next"].filter(Boolean);
    return not.length ? "Not known yet: " + not.join(", and ") + "." : "It knows both batters and the bowler.";
  }

  var api = { state: state, phase: phase, read: read, because: because, known: known, after: after, lean: lean, seven: seven, big: big, wicket: wicket, NAMES: NAMES };
  if (node) module.exports = api;
  else root.Next = api;
})(this);
