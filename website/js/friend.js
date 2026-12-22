/* The friend: turns the match so far into short remarks. Every number comes from
   the feed, the win model or friend-data.js. A remark at ball N may only use balls
   up to N; test/friend.js replays matches to check that. */
(function (root) {
  "use strict";

  var ORD = ["", "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth"];
  function many(n, w, p) { return n + " " + (n === 1 ? w : p || w + "s"); }
  function pct(p) { return p < 0.01 ? "under 1%" : p > 0.99 ? "over 99%" : Math.round(100 * p) + "%"; }
  function pts(x) { return many(Math.round(100 * Math.abs(x)), "point"); }
  function surname(name) {
    var w = String(name).split(" ");
    var two = w.length > 2 && /^(de|du|van|der|le|st|ul)$/i.test(w[w.length - 2]);
    return two ? w.slice(-2).join(" ") : w[w.length - 1];
  }
  function list(a) { return a.length < 2 ? String(a[0]) : a.slice(0, -1).join(", ") + " and " + a[a.length - 1]; }
  function phase(over) { return over <= 6 ? 0 : over <= 15 ? 1 : 2; }
  var PHASE = ["in the first six overs", "in the middle overs", "at the death"];

  /* Did the batter control it? null when the description does not make it clear. */
  function control(text, reader) {
    var w = String(text || "").toLowerCase().match(/[a-z][a-z'-]+/g);
    if (!w || w.length < 3) return null;
    var seen = {}, v = reader.bias;
    w.forEach(function (a, i) {
      [a, i + 1 < w.length ? a + " " + w[i + 1] : null].forEach(function (k) {
        if (k && !seen[k]) { seen[k] = 1; if (Object.prototype.hasOwnProperty.call(reader.w, k)) v += reader.w[k]; }
      });
    });
    var p = 1 / (1 + Math.exp(-v));
    return p > 0.7 ? true : p < 0.2 ? false : null;
  }

  function talk(d, K, tools) {
    var out = [], S = null, side, quiet = {};
    if (!d.balls || !d.balls.length) return out;
    var share = {};
    /* Two Overtons on the field so far? Then they are J Overton and C Overton. */
    function meet(p) { if (p) { var s = surname(p.name); (share[s] = share[s] || {})[p.name] = 1; } }
    function last(name) { var s = surname(name); return share[s] && Object.keys(share[s]).length > 1 ? String(name).charAt(0) + " " + s : s; }
    var short = tools.short, model = !!d.model;
    /* Once a match is in the records, its own meetings must not be counted twice. */
    var fresh = !d.day || !K.through[d.league] || d.day > K.through[d.league];

    function person(p) { return (p && K.people[p.id]) || {}; }
    function chance(b) { return b.innings ? 1 - b.p : b.p; } // for the side batting
    function say(at, kind, rank, text) { side.push({ at: at, kind: kind, rank: rank, text: text }); }
    function rested(key, over, gap) { // stay off a subject for a while
      if (quiet[key] !== undefined && over - quiet[key] < gap) return false;
      quiet[key] = over;
      return true;
    }
    function meeting(b, bat, bowl) {
      var past = K.meet[bat.id + "-" + bowl.id] || [0, 0, 0], now = S.meet[bat.id + "-" + bowl.id] || [0, 0, 0];
      return [past[0] + now[0], past[1] + now[1], past[2] + now[2]];
    }

    function newBatter(b, i, clock) {
      [b.striker, b.other].forEach(function (p) {
        if (!p || S.met[p.id]) return;
        S.met[p.id] = 1;
        if (b.n < 7) return; // openers get no speech
        var k = person(p), h = phase(b.over), t = k.bat && k.bat[h], a = K.base[h];
        if (k.miss && k.miss[1] >= 0.28) {
          say(i, "in", 3, last(p.name) + " is in, and he takes chances. He has mis-hit " + pct(k.miss[1]) + " of his balls since 2025. The average is " + pct(K.miss) + ".");
        } else if (k.miss && k.miss[1] <= 0.17) {
          say(i, "in", 3, last(p.name) + " is in. Few people are in control as often: " + pct(k.miss[1]) + " mis-hits since 2025, when the average is " + pct(K.miss) + ".");
        } else if (t && t[0] >= 100) {
          var sr = 100 * t[1] / t[0], usual = 100 * a[1] / a[0];
          if (sr >= usual * 1.2) say(i, "in", 3, last(p.name) + " is in, and this is his time. He strikes at " + Math.round(sr) + " " + PHASE[h] + ". Most players manage " + Math.round(usual) + ".");
          else if (sr <= usual * 0.85) say(i, "in", 3, last(p.name) + " is in. He usually goes slowly " + PHASE[h] + ": a strike rate of " + Math.round(sr) + ", against " + Math.round(usual) + " for most players.");
        }
      });
    }

    function wicket(b, i, before, clock) {
      var p = b.gone || b.striker, w = b.bowler, runs = p.runs, faced = p.faced, line = last(p.name) + " goes for " + runs + (faced ? " off " + faced : "") + ".";
      var hits = (S.hits[p.id] || []).slice(0, -1).slice(-8), bad = hits.filter(function (x) { return x === false; }).length;
      var m = fresh && w && b.credit ? meeting(b, p, w) : null, extra = "";
      S.fell.push(b.n);
      var close = S.fell.filter(function (n) { return b.n - n <= 12; }).length;
      if (runs >= 75) extra = " What an innings.";
      else if (m && m[2] >= 3 && ORD[m[2]]) extra = " That is the " + ORD[m[2]] + " time " + last(w.name) + " has got him in T20s, in " + many(m[0], "ball") + ".";
      else if (hits.length >= 6 && bad >= 3) extra = " It had been coming: " + bad + " of the " + hits.length + " balls before it were mis-hits.";
      else if (close >= 3) extra = " That is " + close + " wickets in two overs.";
      var swing = model ? before - chance(b) : 0;
      if (!extra && swing < 0.08) extra = " " + short(b.team) + " are " + (b.lost >= 10 ? "all out for " + b.score : b.score + " for " + b.lost) + ".";
      if (swing >= 0.08) extra += " " + short(b.innings ? d.first : d.second) + " gain " + pts(swing) + " and are now at " + pct(1 - chance(b)) + ".";
      say(i, "wicket", 9, line + extra);
    }

    function luck(b, i, clock) {
      var p = b.striker;
      if (!p) return;
      var h = S.hits[p.id] || [], recent = h.slice(-6), bad = recent.filter(function (x) { return x === false; }).length;
      if (b.drop && !b.out) {
        say(i, "drop", 8, last(p.name) + " gets a second chance on " + p.runs + ". In 705 drops I know of, the batter added 19 more on average, but half added 12 or fewer.");
      } else if (recent.length === 6 && bad >= 4 && !b.out && rested("luck" + p.id, clock, 5)) {
        say(i, "luck", 5, last(p.name) + " is living dangerously. He has mis-hit " + bad + " of his last 6.");
      } else if (h.length >= 20 && !b.out && h.slice(-20).filter(function (x) { return x === false; }).length <= 1 && rested("calm" + p.id, clock, 20)) {
        say(i, "calm", 4, last(p.name) + " looks completely in control. I count " + (h.slice(-20).indexOf(false) < 0 ? "no clear mis-hits" : "one clear mis-hit") + " in his last 20 balls.");
      }
    }

    function milestone(b, i) {
      var p = b.striker;
      if (!p || !b.batRuns) return;
      var mark = p.runs >= 100 && p.runs - b.batRuns < 100 ? 100 : p.runs >= 50 && p.runs - b.batRuns < 50 ? 50 : 0;
      if (!mark) return;
      var h = S.hits[p.id] || [], bad = h.filter(function (x) { return x === false; }).length, share = h.length ? bad / h.length : 0;
      say(i, "mark", 9, (mark === 100 ? "A hundred for " : "Fifty for ") + last(p.name) + ", off " + many(p.faced, "ball") + "." +
        (h.length < 15 ? "" : share <= 0.12 ? " Hardly a mis-hit in it: I count " + bad + "." : share >= 0.3 ? " It has not all been clean. I count " + bad + " mis-hits." : ""));
    }

    function duel(b, i, clock) {
      var a = b.striker, w = b.bowler;
      if (!a || !w || b.out || !fresh) return;
      var key = a.id + "-" + w.id;
      if (S.duel[key]) return;
      S.duel[key] = 1;
      var m = K.meet[key];
      if (!m || m[0] < 18) return;
      if (m[2] >= 3 && m[0] / m[2] <= 13) say(i, "duel", 6, "Watch this one. " + last(w.name) + " has got " + last(a.name) + " " + many(m[2], "time") + " in " + m[0] + " balls.");
      else if (m[0] >= 30 && m[1] / m[0] >= 1.75) say(i, "duel", 6, last(a.name) + " enjoys facing " + last(w.name) + ": " + m[1] + " runs off " + m[0] + " balls, and " + (m[2] === 0 ? "never out to him" : m[2] === 1 ? "out to him only once" : "out to him " + m[2] + " times") + ".");
    }

    /* Everything known before ball i: overs bowled, form, the score, and each
       bowler's effect on the over about to start. */
    function room(i) {
      var C = tools.captain;
      if (!C || !C.data[d.league] || !model || !i) return null;
      var from = i, was = d.balls[i - 1];
      while (from > 0 && d.balls[from - 1].innings === was.innings) from--;
      var part = d.balls.slice(from, i), names = {}, ls = C.lines(part);
      part.forEach(function (x) { if (x.bowler) names[x.bowler.id] = x.bowler.name; });
      var r = { t: C.tally(ls), names: names, form: C.today(C.data, ls), s: { innings: was.innings, n: was.n, score: was.score, lost: was.lost, target: was.target } };
      r.value = C.worth(tools.curve, d.model, r.s);
      r.rate = function (id) {
        var e = C.effect(C.data, id, r.t.done, r.t.pair, r.form[id]);
        e.id = id; e.pair = r.t.pair;
        return e;
      };
      return r;
    }

    /* The plainest reason the brain likes or dislikes a bowler here. */
    function why(e, good) {
      var C = tools.captain.data, sign = good ? -1 : 1, b = C.players[e.id] || {}, hands = {};
      e.pair.forEach(function (p) { var q = C.players[p]; if (q) hands[q.h] = 1; });
      if (sign * e.match >= 0.25) {
        var one = Object.keys(hands).length === 1 ? (hands[1] ? "two left-handers" : "two right-handers") : "these two batters";
        return good ? "the match-up suits him against " + one : "these are the wrong batters for him";
      }
      if (sign * e.today >= 0.15) return good ? "he has bowled well today" : "he has been expensive today";
      if (good && e.lift >= 0.08) return "he is likelier than most to strike";
      if (!good && e.lift <= -0.05) return "he rarely strikes in this phase";
      return good && e.runs <= -0.5 ? "he is the harder man to hit" : "";
    }

    function brave(b, i) {
      var C = tools.captain, r = b.over >= 7 && b.bowler ? room(i) : null;
      if (!r || r.t.done !== b.over - 1) return;
      var p = C.pick(C.data[d.league], r.t), id = b.bowler.id, isNew = !(id in r.t.spells), chance = isNew ? p.OTHER : p[id];
      if (chance === undefined) return;
      /* One over seldom moves a match by a point, so the friend talks in runs, over the
         rest of the innings: saving a good bowler for later is not a mistake. */
      var name = last(b.bowler.name), mine = r.rate(id), plan = C.solve(C.data, r.t, r.value, r.form, id), miss = plan.miss(id);
      var best = plan.best !== id && r.names[plan.best] ? r.rate(plan.best) : null;
      var gap = best && best.known && mine.known ? miss : 0, rare = chance < (isNew ? 0.05 : 0.07);
      if (rare) {
        var text = isNew ? "That is brave. " + name + " has not bowled all innings, and he gets over " + b.over + ". I gave any new bowler " + pct(chance) + "."
          : "That is brave. " + name + " gets over " + b.over + ", and I had it at " + pct(chance) + ".";
        if (gap >= 0.7) { var w = why(best, true); text += " I would have gone to " + last(r.names[best.id]) + (w ? ": " + w : "") + ". Over the rest of the innings, by my count, that is " + gap.toFixed(1) + " runs better."; }
        else if (mine.known && miss < 0.05) { var g = why(mine, true); text += " I like it" + (g ? ": " + g : "") + "."; }
        S.dare = { over: b.over, id: id };
        say(i, "brave", 8, text);
      } else if (gap >= 1 && rested("mine", b.innings * 20 + b.over, 4)) {
        var u = why(mine, false), v = why(best, true);
        say(i, "mine", 6, name + " would not be my choice here" + (u ? ": " + u : "") + ". I would bowl " + last(r.names[best.id]) + (v ? ", because " + v : "") + ". Even counting the overs still to come, I make that " + gap.toFixed(1) + " runs better.");
      }
    }

    function myPlan(b, i) {
      var r = room(i + 1), C = tools.captain;
      if (!r || r.t.done !== b.over) return;
      var value = r.value, plan = C.solve(C.data, r.t, value, r.form), mine = {}, order = [];
      if (plan.overs.some(function (o) { return o.bowler === "OTHER" || !(C.data.players[o.bowler] || {}).wr; })) return;
      plan.overs.forEach(function (o) { if (!mine[o.bowler]) { mine[o.bowler] = []; order.push(o.bowler); } mine[o.bowler].push(o.over); });
      var left = Object.keys(r.t.spells).map(function (p) { return [p, 4 - r.t.spells[p].length]; }), all = left.reduce(function (s, x) { return s + x[1]; }, 0), even = 0;
      for (var n = b.over; n < 20; n++) even += left.reduce(function (s, x) { return s + x[1] * C.price(C.data, x[0], n, value, n === b.over ? r.t.pair : null, n === b.over ? r.form[x[0]] : null); }, 0) / all;
      if (even - plan.cost < 1.5) return;
      var odd = plan.overs.filter(function (o) { var k = K.people[o.bowler]; return o.over >= 16 && !(k && k.bowl && k.bowl[2][0] >= 60); })[0];
      say(i, "plan", 6, "If it were my call: " + order.map(function (p) { return last(r.names[p]) + " " + list(mine[p]); }).join(", ") + ". Counting runs and wickets, that is worth about " + Math.round(even - plan.cost) + " runs more than sharing the overs evenly." + (odd ? " I know " + last(r.names[odd.bowler]) + " rarely bowls at the death. That is the gamble in it." : ""));
    }

    /* Who is left to bat, from the team sheet and everyone seen so far. */
    function waiting(b, i) {
      var sheet = tools.batting && tools.sheets && tools.sheets[b.team];
      if (!sheet || !tools.batting.data.base[d.league]) return null;
      var seen = {}, names = {};
      for (var j = i; j >= 0 && d.balls[j].innings === b.innings; j--) [d.balls[j].striker, d.balls[j].other].forEach(function (p) { if (p) seen[p.id] = 1; });
      var pool = sheet.filter(function (p) { names[p.id] = p.name; return !seen[p.id]; }).map(function (p) { return p.id; });
      return pool.length > 1 ? { pool: pool, names: names } : null;
    }

    /* At a wicket: work out who should come in. Spoken only once he walks out. */
    function vacancy(b, i) {
      var w = b.n < 116 && b.lost < 9 ? waiting(b, i) : null, gone = b.gone || b.striker;
      if (!w || !gone) return;
      var stay = b.striker && b.striker.id === gone.id ? b.other : b.striker;
      if (!stay) return;
      var B = tools.batting, h = B.phase(b.n);
      S.vacant = { w: w, chance: B.choice(B.data, w.pool, { h: h, lost: b.lost, mate: B.who(B.data, stay.id).h }), rows: B.solve(B.data, d.league, b.n, stay.id, stay.faced || 0, w.pool), n: b.n, lost: b.lost };
    }

    function arrival(b, i) {
      var v = S.vacant, p = [b.striker, b.other].filter(function (x) { return x && !S.met[x.id]; })[0];
      if (!v || !p) return;
      S.vacant = null;
      var B = tools.batting, chance = v.chance[p.id], me = B.data.players[p.id], best = v.rows[0], row = v.rows.filter(function (r) { return r.id === p.id; })[0];
      if (chance === undefined || !me || me.n < 10) return;
      var known = best && B.data.players[best.id] && B.data.players[best.id].n >= 10, gap = row ? row.miss : 0, usual = Math.round(me.pos), at = v.lost + 2, text = "";
      if (chance < 0.07) {
        text = "That is a surprise. " + last(p.name) + " comes in at number " + at + (Math.abs(usual - at) >= 2 ? ", and he usually bats around " + usual : "") + ". I had it at " + pct(chance) + ".";
        if (row && gap < 0.3) text += " I like it. By my count nobody left would add more from here.";
        else if (known && gap >= 0.8) text += " I would have sent " + last(v.w.names[best.id]) + ", for about " + many(Math.round(gap), "run") + " more by the end.";
        say(i, "sent", 8, text);
      } else if (known && row && gap >= 1 && best.id !== p.id) {
        say(i, "sent", 6, "I would have sent " + last(v.w.names[best.id]) + " in before " + last(p.name) + ". Playing out the rest of the innings, I get about " + many(Math.round(gap), "run") + " more that way.");
      }
    }

    /* What a wicket is worth decides between risk and patience. */
    function tempo(b, i) {
      var left = 120 - b.n, need = b.innings ? b.target - b.score : 0;
      if (!tools.captain || !model || left < 12 || b.lost > 7 || (b.innings && need <= 6)) return;
      var w = tools.captain.worth(tools.curve, d.model, { innings: b.innings, n: b.n, score: b.score, lost: b.lost, target: b.target }), p = chance(b);
      if (p < 0.03 || p > 0.97) return;
      if (w <= 4 && !S.swing) {
        S.swing = 1;
        say(i, "tempo", 6, "Time for " + short(b.team) + " to swing. Losing a wicket now would hurt them about as much as " + many(Math.round(w), "run") + ", so the risk is cheap.");
      } else if (w >= 11 && b.n >= 36 && !S.calmly && !S.swing) {
        S.calmly = 1;
        say(i, "tempo", 5, "No need for " + short(b.team) + " to gamble. A wicket here would hurt as much as losing " + (w >= 14.5 ? "15 runs or more" : Math.round(w) + " runs") + ".");
      }
    }

    /* The over to go after: a bowler clearly easier than the average one. */
    function target(b, i) {
      var r = b.over >= 4 && b.bowler ? room(i) : null;
      if (!r || r.t.done !== b.over - 1) return;
      var e = r.rate(b.bowler.id);
      if (!e.known || e.runs < 0.9 || !rested("target", b.innings * 20 + b.over, 6)) return;
      var u = why(e, false);
      say(i, "target", 5, "This is an over to attack. " + last(b.bowler.name) + " should cost about " + e.runs.toFixed(1) + " more than an average bowler here" + (u ? ": " + u : "") + ".");
    }

    function overEnd(b, i, clock) {
      var p = model ? chance(b) : 0, team = short(b.team), other = short(b.innings ? d.first : d.second), done = b.n / 6;
      var move = model ? p - S.start : 0, live = b.lost < 10 && !(b.innings && b.score >= b.target) && b.n < 120;
      if (S.dare && S.dare.over === b.over && b.bowler && b.bowler.id === S.dare.id) {
        say(i, "dare", 7, "How the brave call went: " + many(S.overRuns, "run") + (S.overWk ? " and " + many(S.overWk, "wicket") : ", no wicket") + ".");
      }
      if (!live) return;
      if (done >= 6 && done <= 18) tempo(b, i);
      if (S.overWk >= 2 && b.bowler && S.overBy === b.bowler.id) {
        say(i, "turn", 9, "What an over from " + last(b.bowler.name) + ": " + S.overWk + " wickets for " + many(S.overRuns, "run") + "." + (move <= -0.05 ? " " + other + " go up " + pts(move) + " to " + pct(1 - p) + "." : ""));
      } else if (Math.abs(move) >= 0.1 && !S.overWk) {
        say(i, "turn", 7, "That over mattered: " + many(S.overRuns, "run") + " from " + (b.bowler ? last(b.bowler.name) : "it") + ". " + (move > 0 ? team : other) + " go up " + pts(move) + " to " + pct(move > 0 ? p : 1 - p) + ".");
      }
      if (model && d.balls[i].n >= 24) {
        var lead = p > 0.55 ? 1 : p < 0.45 ? -1 : 0;
        if (lead && S.lead && lead !== S.lead) say(i, "lead", 7, (lead > 0 ? team : other) + " are favourites now, at " + pct(lead > 0 ? p : 1 - p) + ".");
        if (lead) S.lead = lead;
      }
      if (b.innings && (done === 6 || done === 10 || done === 15) && model && tools.evidence) {
        var w = tools.evidence(d.model.chases, { completed: done, score: b.score, wickets: b.lost, target: b.target }).won;
        if (w.matches >= 15) say(i, "memory", 6, "I have seen " + w.matches + " chases like this one. " + w.count + " were won.");
        else if (w.matches) say(i, "memory", 5, "Not many chases have looked like this. I know of " + w.matches + ", and " + w.count + (w.count === 1 ? " was" : " were") + " won, so do not trust me too much here.");
        else say(i, "memory", 5, "I have never seen a chase quite like this, so take my number with care.");
      }
      if (S.dry >= 18 && rested("dry" + b.innings, clock, 4)) {
        var rate = b.innings ? " They need " + (6 * (b.target - b.score) / (120 - b.n)).toFixed(1) + " an over now." : "";
        say(i, "dry", 4, "No boundary for " + S.dry + " balls." + rate);
      }
      if (done === 14) myPlan(b, i);
      if (b.innings && done === 19) {
        var need = b.target - b.score;
        say(i, "finish", 8, many(need, "run") + " needed off the last over, " + many(10 - b.lost, "wicket") + " left." + (model ? " I make it " + pct(p) + " for " + team + "." : ""));
      }
    }

    d.balls.forEach(function (b, i) {
      if (!S || S.innings !== b.innings) {
        S = { innings: b.innings, met: {}, hits: {}, meet: {}, duel: {}, bowled: {}, fell: [], dry: 0, over: null, lead: 0, start: 0, overRuns: 0, overWk: 0, overBy: null };
        S.before = model ? chance(b.innings ? { innings: 1, p: tools.start(d, b.target) } : { innings: 0, p: d.start }) : 0;
      }
      side = [];
      [b.striker, b.other, b.bowler].forEach(meet);
      var clock = b.innings * 20 + b.over;
      if (S.over !== b.over) { S.over = b.over; S.start = S.before; S.overRuns = 0; S.overWk = 0; S.overBy = b.bowler && b.bowler.id; }
      S.overRuns += b.runs;
      if (b.out) S.overWk++;
      if (b.bowler && b.bowler.id !== S.overBy) S.overBy = null; // two bowlers shared the over
      if (b.legal) S.dry = b.kind === "four" || b.kind === "six" ? 0 : S.dry + 1;
      var hit = b.legal && b.striker ? (b.out && b.credit ? false : control(b.words, K.reader)) : undefined;
      if (hit !== undefined) (S.hits[b.striker.id] = S.hits[b.striker.id] || []).push(hit);
      if (b.striker && b.bowler) {
        var key = b.striker.id + "-" + b.bowler.id, m = (S.meet[key] = S.meet[key] || [0, 0, 0]);
        if (b.legal) { m[0]++; m[1] += b.batRuns; }
        if (b.out && b.credit) m[2]++;
        var s = (S.bowled[b.bowler.id] = S.bowled[b.bowler.id] || { overs: {}, name: b.bowler.name });
        s.overs[b.over] = 1;
      }
      if (d.balls[i - 1] && d.balls[i - 1].innings === b.innings && d.balls[i - 1].over !== b.over) { brave(b, i); target(b, i); }
      duel(b, i, clock);
      arrival(b, i);
      newBatter(b, i, clock);
      if (b.out) { wicket(b, i, S.before, clock); vacancy(b, i); } else { milestone(b, i); luck(b, i, clock); }
      if (b.legal && b.n % 6 === 0) overEnd(b, i, clock);
      if (b.innings && b.score >= b.target) say(i, "end", 10, short(b.team) + " have done it, with " + many(120 - b.n, "ball") + " to spare.");
      else if (b.innings && (b.lost >= 10 || b.n >= 120)) say(i, "end", 10, b.score === b.target - 1 ? "Scores level. This one needs a Super Over." : short(d.first) + " win by " + many(b.target - 1 - b.score, "run") + ".");
      else if (!b.innings && (b.lost >= 10 || b.n >= 120) && model) say(i, "break", 9, short(d.first) + " finish on " + b.score + ". The recent average is " + Math.round(d.model.par) + ". " + short(d.second) + " start the chase at " + pct(1 - tools.start(d, b.score + 1)) + ".");
      if (model) S.before = chance(b);
      side.sort(function (x, y) { return y.rank - x.rank; });
      /* One remark a ball, two if something big happened. Small talk waits. */
      side.slice(0, side.length && side[0].rank >= 8 ? 2 : 1).forEach(function (x) {
        var prev = out[out.length - 1];
        if (x.rank <= 5 && prev && prev.innings === b.innings && b.n - prev.n < 6) return;
        x.innings = b.innings; x.n = b.n; x.over = b.over;
        out.push(x);
      });
    });
    return out;
  }

  var api = { talk: talk, control: control };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Friend = api;
})(this);
