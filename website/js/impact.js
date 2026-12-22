/* The IPL's Impact Player, read from ESPN's match notes. One swap a team, in either
   innings, before an innings or an over, or after a wicket. The man who goes off takes
   no more part. Checked against real swaps in docs/research/judge.md, part 9. */
(function (root) {
  "use strict";
  function plain(s) { return String(s || "").toLowerCase().normalize("NFD").replace(/[^a-z ]/g, " ").replace(/\s+/g, " ").trim(); }

  /* One letter added, dropped or changed: Mohammad and Mohammed. */
  function near(a, b) {
    if (a === b) return true;
    if (a.length < 4 || Math.abs(a.length - b.length) > 1) return false;
    var i = 0, j = 0;
    while (i < a.length && a[i] === b[i]) i++;
    while (j < Math.min(a.length, b.length) - i && a[a.length - 1 - j] === b[b.length - 1 - j]) j++;
    return Math.max(a.length, b.length) - i - j <= 1;
  }

  /* RG Sharma, MK Lomror: every name but the last given only as capitals. */
  function short(s) { return /^([A-Z]{1,4}[. ]+)+\S+$/.test(String(s).trim()); }

  /* Mitch and Mitchell. */
  function same(a, b) { return near(a, b) || (Math.min(a.length, b.length) > 2 && (a.indexOf(b) === 0 || b.indexOf(a) === 0)); }

  /* The one man this name fits, or null if none or several do: a wrong man is worse than
     an unknown one. Full names first; initials only where a side has nothing else.
     companion/bench.py match_name does the same. */
  function find(name, men) {
    var full = plain(name), w = full.split(" "), end = w[w.length - 1], tests = [
      function (q) { return q.join("") === w.join(""); },
      function (q) { return near(q[q.length - 1], end) && same(q[0], w[0]) && q[0].length > 1; },
      function (q) {
        var a = q.filter(function (x) { return x.length > 1; }), b = w.filter(function (x) { return x.length > 1; }), few = a.length < b.length ? a : b, many = few === a ? b : a;
        return few.length > 1 && few.every(function (x) { return many.some(function (y) { return near(x, y); }); });
      },
      function (q, p) { return (short(name) || short(p.name)) && near(q[q.length - 1], end) && q[0][0] === w[0][0]; }
    ];
    if (!full) return null;
    for (var i = 0; i < tests.length; i++) {
      var hit = men.filter(function (p) { var q = plain(p.name); return q && tests[i](q.split(" "), p); });
      if (hit.length) return hit.length === 1 ? hit[0] : null;
    }
    return null;
  }

  /* team -> { options, on, off, bat, at }: the five named at the toss, who came in, who
     went off, whose innings it was and the legal balls bowled in it. */
  function read(summary, sheets) {
    var out = {}, teams = {};
    ((summary && summary.rosters) || []).forEach(function (t) { [t.team.displayName, t.team.abbreviation].forEach(function (n) { if (n) teams[plain(n)] = t.team.displayName; }); });
    var notes = ((summary && summary.notes) || []).map(function (n) { return String(n.text || ""); });
    /* The fives first, whatever order the notes come in: they show which man was on the bench. */
    notes.forEach(function (text) {
      var m = /^(.+?)\s+impact\s+(?:player\s+)?(?:subs|list)\s*[:-]+\s*(.+)$/i.exec(text), t = m && teams[plain(m[1])];
      if (t) (out[t] = out[t] || {}).options = m[2].split(/,|\band\b/).map(function (s) { return s.replace(/[.\s]+$/, "").trim(); }).filter(Boolean);
    });
    notes.forEach(function (text) {
      var m = /^(.+?)\s+(?:impact\s+)?(?:player\s+)?sub\s*:\s*(.+?)\s+(?:in\s+)?for\s+(.+?)\s*\(\s*(.+?)(?:\s+innings)?\s*,\s*(\d+)(?:\.(\d))?/i.exec(text), t = m && teams[plain(m[1])];
      if (!t || !teams[plain(m[4])]) return;
      var on = find(m[2], sheets[t] || []), off = find(m[3], sheets[t] || []);
      /* Only one of the five can come on, so a note with the two men the wrong way round shows. */
      var five = ((out[t] || {}).options || []).map(function (n) { return { name: n }; });
      if (on && off && five.length && !find(on.name, five) && find(off.name, five)) { var turn = on; on = off; off = turn; }
      if (on && off && on !== off) { var o = (out[t] = out[t] || {}); o.on = on; o.off = off; o.bat = teams[plain(m[4])]; o.at = 6 * m[5] + +(m[6] || 0); }
    });
    return out;
  }

  function known(D, name, playing) {
    var p = find(name, Object.keys(D.men).filter(function (id) { return !playing[id]; }).map(function (id) { return { id: id, name: D.men[id][0] }; }));
    return p && p.id;
  }

  /* The five in the order captains are likely to use them: a bowler or a batter, by who bats
     first, and the place on the list. The order held up on a new season; the percentages did
     not (docs/research/judge.md, part 10 again), so only the order is given. */
  function scores(D, options, playing, batsFirst) {
    var on = {}, f = batsFirst ? 1 : 0;
    playing.forEach(function (id) { on[id] = 1; });
    var z = options.map(function (name, i) {
      var id = known(D, name, on), m = id && D.men[id], ball = m && m[1] >= 1.5 ? 1 : 0, early = Math.max(0, 8.5 - (m ? m[2] : 8.5)) / 4;
      return [ball * f, ball * (1 - f), early * (1 - f), early * f, i ? 0 : 1].reduce(function (a, v, j) { return a + (v - D.mean[j]) / D.scale[j] * D.beta[j]; }, 0);
    });
    var top = Math.max.apply(null, z), e = z.map(function (v) { return Math.exp(v - top); }), sum = e.reduce(function (a, b) { return a + b; }, 0);
    return e.map(function (v) { return v / sum; });
  }
  function ranked(D, options, playing, batsFirst) {
    var p = scores(D, options, playing, batsFirst);
    return options.map(function (name, i) { return { name: name, p: p[i] }; }).sort(function (a, b) { return b.p - a.p; })
      .map(function (o, i) { return { name: o.name, word: i === 0 ? "Most likely" : i < 3 ? "Possible" : "Unlikely" }; });
  }

  /* The eleven who can play. Without `ball`, as things stand; with it, just before that ball. */
  function side(sheet, swap, ball, first) {
    if (!sheet || !swap || !swap.on) return sheet;
    var when = swap.bat === first ? 0 : 1, done = !ball || ball.innings > when || (ball.innings === when && (ball.n > swap.at || (ball.n === swap.at && !ball.legal)));
    var gone = done ? swap.off.id : swap.on.id;
    return sheet.filter(function (p) { return p.id !== gone; });
  }

  /* How often a fielding side with its swap still to make brings a new man on and he
     bowls the next over: IPL 2023-26. It has not happened in a first innings. */
  function fresh(innings, over) { return !innings ? 0 : over === 1 ? 0.11 : over < 7 ? 0.02 : 0.09; }

  var api = { scores: scores, ranked: ranked, find: find, read: read, side: side, fresh: fresh };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Impact = api;
})(this);
