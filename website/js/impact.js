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

  /* The one man on the sheet this name fits, or null if none or several do. */
  function find(name, sheet) {
    var n = plain(name), w = n.split(" "), first = w[0], last = w[w.length - 1];
    var tests = [
      function (p) { return p === n; },
      function (p) { var q = p.split(" "); return near(q[q.length - 1], last) && near(q[0], first); },
      function (p) { var q = p.split(" "); return near(q[q.length - 1], last) && q[0][0] === first[0]; },
      function (p) { var q = p.split(" "); return near(q[q.length - 1], last); },
      function (p) { var q = p.split(" "); return w.some(function (x) { return x.length > 3 && q.some(function (y) { return near(x, y); }); }); }
    ];
    for (var i = 0; i < tests.length; i++) {
      var hit = sheet.filter(function (p) { return tests[i](plain(p.name)); });
      if (hit.length) return hit.length === 1 ? hit[0] : null;
    }
    return null;
  }

  /* team -> { options, on, off, bat, at }: the five named at the toss, who came in, who
     went off, whose innings it was and the legal balls bowled in it. */
  function read(summary, sheets) {
    var out = {}, teams = {};
    ((summary && summary.rosters) || []).forEach(function (t) { [t.team.displayName, t.team.abbreviation].forEach(function (n) { if (n) teams[plain(n)] = t.team.displayName; }); });
    ((summary && summary.notes) || []).forEach(function (note) {
      var text = String(note.text || ""), m = /^(.+?)\s+impact\s+(?:player\s+)?(?:subs|list)\s*[:-]+\s*(.+)$/i.exec(text), t;
      if (m && (t = teams[plain(m[1])])) { (out[t] = out[t] || {}).options = m[2].split(/,|\band\b/).map(function (s) { return s.trim(); }).filter(Boolean); return; }
      m = /^(.+?)\s+(?:impact\s+)?(?:player\s+)?sub\s*:\s*(.+?)\s+(?:in\s+)?for\s+(.+?)\s*\(\s*(.+?)(?:\s+innings)?\s*,\s*(\d+)(?:\.(\d))?/i.exec(text);
      if (!m || !(t = teams[plain(m[1])]) || !teams[plain(m[4])]) return;
      var on = find(m[2], sheets[t] || []), off = find(m[3], sheets[t] || []);
      if (on && off && on !== off) { var o = (out[t] = out[t] || {}); o.on = on; o.off = off; o.bat = teams[plain(m[4])]; o.at = 6 * m[5] + +(m[6] || 0); }
    });
    return out;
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

  var api = { find: find, read: read, side: side, fresh: fresh };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Impact = api;
})(this);
