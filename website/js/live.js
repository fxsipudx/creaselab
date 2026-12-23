(function () {
  "use strict";
  var API = "https://site.api.espn.com/apis/site/v2/sports/cricket/";
  var SERIES = { bbl: 8044, ipl: 8048 };
  var POLL = 15000;
  var $ = function (id) { return document.getElementById(id); };
  var S = { league: "bbl", id: null, events: [], balls: [], sheets: {}, swaps: {}, order: {}, tab: "bowling", data: null, at: null, pinned: false, timer: 0, stamp: 0, turn: 0 };

  /* ---------- small helpers ---------- */
  function pct(p) {
    if (p > 0 && p < 0.01) return "under 1%";
    if (p < 1 && p > 0.99) return "over 99%";
    return Math.round(100 * p) + "%";
  }
  function many(n, word) { return n + " " + word + (n === 1 ? "" : "s"); }
  function over(n) { return Math.floor(n / 6) + (n % 6 ? "." + n % 6 : ""); }
  var short = Balls.short;
  function el(tag, text, cls) {
    var n = document.createElement(tag);
    if (text !== undefined && text !== null) n.textContent = text;
    if (cls) n.className = cls;
    return n;
  }
  function get(url) {
    return fetch(url, { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error("status " + r.status);
      return r.json();
    });
  }
  function day(offset) {
    return new Date(Date.now() - offset * 864e5).toISOString().slice(0, 10).replace(/-/g, "");
  }

  /* Every slot on the page keeps its place. With nothing to say it says why. */
  function slot(name, on, why) {
    $(name + "-body").hidden = !on;
    $(name + "-none").hidden = on;
    if (!on) $(name + "-none").textContent = why;
    return on;
  }
  /* Rows keep the order they had when `key` last changed, so nobody loses his place in a table. */
  function steady(name, key, ids) {
    var o = S.order[name];
    if (!o || o.key !== key) o = S.order[name] = { key: key, ids: ids.slice() };
    ids.forEach(function (k) { if (o.ids.indexOf(k) < 0) o.ids.push(k); });
    return o.ids.filter(function (k) { return ids.indexOf(k) >= 0; });
  }

  /* ---------- feed ---------- */
  function side(event, i) { return event.competitions[0].competitors[i]; }
  function phase(event) { return event.competitions[0].status.type.state; }
  function findMatches(league) {
    var base = API + SERIES[league] + "/scoreboard";
    var ask = function (days) {
      return Promise.all(days.map(function (d) {
        return get(base + (d ? "?dates=" + d : "")).then(function (r) { return r.events || []; }, function () { return null; });
      }));
    };
    /* Today, then three days back. */
    return ask(["", day(1), day(2), day(3)]).then(function (lists) {
      if (lists.every(function (l) { return l === null; })) throw new Error("feed");
      var seen = {}, all = [];
      lists.forEach(function (l) {
        (l || []).forEach(function (e) { if (!seen[e.id]) { seen[e.id] = 1; all.push(e); } });
      });
      return all.sort(function (a, b) { return a.date < b.date ? 1 : -1; });
    });
  }
  /* ---------- match model ---------- */
  function build(event, items) {
    var names = [0, 1].map(function (i) { return side(event, i).team.displayName; });
    var d = Balls.match(Balls.read(items), names, LIVE[S.league], Curve, event.competitions[0].status.summary);
    d.event = event; d.state = phase(event); d.league = S.league; d.day = event.date.slice(0, 10);
    if (!d.balls.length) return d;
    d.said = Friend.talk(d, FRIEND, { short: short, start: Balls.chaseStart(Curve), evidence: Engine.evidence, captain: Object.assign({ data: CAPTAIN }, Captain), curve: Curve, batting: Object.assign({ data: BATTING }, Batting), sheets: S.sheets, swaps: S.swaps, side: Impact.side });
    var w = event.competitions[0].competitors.filter(function (c) { return String(c.winner) === "true"; });
    d.winner = d.state === "post" && w.length === 1 ? w[0].team.displayName : null;
    return d;
  }

  /* ---------- words ---------- */
  function headline(d) {
    var b = d.now;
    if (d.state === "post") return d.winner ? short(d.winner) + " won" : "Match over";
    if (!b.innings) return short(d.first) + " are " + b.score + " for " + b.lost;
    var need = b.target - b.score;
    if (need <= 0) return short(d.second) + " have got there";
    if (b.n >= d.limit || b.lost >= 10) return need === 1 ? "Scores level" : short(d.first) + " have won";
    return short(d.second) + " need " + need + " off " + (d.limit - b.n);
  }
  function subline(d) {
    var b = d.now;
    if (d.state === "post") return d.event.competitions[0].status.summary || "";
    if (!b.innings) {
      return "After " + over(b.n) + " overs, " + many(10 - b.lost, "wicket") + " left." +
        (d.model ? " Heading for about " + Math.round(Curve.projected(d.model, b)) + ". A recent average first innings is " + Math.round(d.model.par) + "." : "");
    }
    var balls = d.limit - b.n, need = b.target - b.score;
    if (!balls || need <= 0 || b.lost >= 10) return "";
    return many(10 - b.lost, "wicket") + " left, " + (6 * need / balls).toFixed(1) + " an over. Chasing " + b.target + ".";
  }

  /* ---------- drawing ---------- */
  function drawChance(d) {
    var box = $("chance-box");
    box.hidden = !!d.why || !d.model;
    $("no-model").hidden = !d.why;
    $("no-model").textContent = d.why;
    if (box.hidden) return;
    var p = d.winner ? (d.winner === d.first ? 1 : 0) : d.now.p;
    $("first-name").textContent = short(d.first);
    $("second-name").textContent = short(d.second);
    $("first-chance").textContent = d.winner ? (p ? "Won" : "Lost") : pct(p);
    $("second-chance").textContent = d.winner ? (p ? "Lost" : "Won") : pct(1 - p);
    $("live-bar").style.width = 100 * p + "%";
  }

  var NS = "http://www.w3.org/2000/svg";
  function add(parent, tag, attrs, text) {
    var n = document.createElementNS(NS, tag);
    Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (text) n.textContent = text;
    parent.appendChild(n);
    return n;
  }
  function drawGraph(d) {
    $("graph-body").hidden = !d.model;
    if (!d.model) return;
    var svg = $("graph");
    svg.textContent = "";
    var narrow = window.innerWidth < 640;
    var W = narrow ? 400 : 1000, H = narrow ? 300 : 340, L = 44, R = 8, T = 26, B = 28;
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    var x = function (b) { return L + (W - L - R) * (b.innings * 120 + b.n) / 240; };
    var y = function (p) { return T + (H - T - B) * (1 - p); };
    [0, 0.25, 0.5, 0.75, 1].forEach(function (p) {
      add(svg, "line", { class: p === 0.5 ? "half" : "grid", x1: L, x2: W - R, y1: y(p), y2: y(p) });
      add(svg, "text", { x: L - 8, y: y(p) + 5, "text-anchor": "end" }, Math.round(100 * p) + "%");
    });
    add(svg, "line", { class: "break", x1: x({ innings: 1, n: 0 }), x2: x({ innings: 1, n: 0 }), y1: T, y2: H - B });
    [[0, 60, short(d.first) + " bat"], [1, 60, short(d.second) + " bat"]].forEach(function (a) {
      add(svg, "text", { x: x({ innings: a[0], n: a[1] }), y: H - 6, "text-anchor": "middle" }, a[2]);
    });
    add(svg, "text", { class: "v", x: L, y: 16 }, "Chance " + short(d.first) + " win");
    var points = [{ innings: 0, n: 0, p: d.start }].concat(d.balls);
    if (d.now.text === "Innings break") points.push(d.now);
    add(svg, "polyline", { class: "run", points: points.map(function (b) { return x(b).toFixed(1) + "," + y(b.p).toFixed(1); }).join(" ") });
    d.balls.forEach(function (b) { if (b.out) add(svg, "circle", { class: "out", cx: x(b), cy: y(b.p), r: narrow ? 4.5 : 5.5 }); });
    S.mark = add(svg, "g", { class: "mark" });
    add(S.mark, "line", { y1: T, y2: H - B, x1: 0, x2: 0 });
    add(S.mark, "circle", { r: 7, cx: 0, cy: 0 });
    S.place = function (b) {
      S.mark.setAttribute("transform", "translate(" + x(b) + ",0)");
      S.mark.lastChild.setAttribute("cy", y(b.p));
    };
    var scrub = $("scrub");
    scrub.max = d.balls.length - 1;
    if (!S.pinned || S.at === null || S.at > d.balls.length - 1) S.at = d.balls.length - 1;
    scrub.value = S.at;
    point(S.at);
  }
  function point(i) {
    var d = S.data, b = d.balls[i];
    if (!b || !d.model) return;
    S.at = i;
    S.place(b);
    var line = "Over " + (Math.floor((b.n - 1) / 6) + 1) + ", " + short(b.team) + " " + b.score + "/" + b.lost + ": " + b.text + ". " +
      short(d.first) + " " + pct(b.p) + ", " + short(d.second) + " " + pct(1 - b.p) + ".";
    $("ball-text").textContent = line;
    $("scrub").setAttribute("aria-valuetext", line);
  }

  /* This over, ball by ball, and what the last ball did to the win chance. */
  function drawOver(d) {
    var b = d.balls[d.balls.length - 1], mine = d.balls.filter(function (z) { return z.innings === b.innings && z.over === b.over; }), box = $("over-balls");
    $("over-part").hidden = d.state !== "in";
    $("over-title").textContent = "Over " + b.over;
    box.textContent = "";
    mine.forEach(function (z) {
      var wide = !z.legal, sign = z.out ? "W" : wide ? (/no.?ball/i.test(z.kind + " " + z.text) ? "nb" : "wd") : String(z.runs);
      var li = el("li", sign, z.out ? "wkt" : z.runs >= 4 && !wide ? "hit" : "");
      li.setAttribute("aria-label", z.text); box.appendChild(li);
    });
    for (var left = 6 - mine.filter(function (z) { return z.legal; }).length; left > 0; left--) { var gap = el("li", "", "to-come"); gap.setAttribute("aria-hidden", "true"); box.appendChild(gap); }
    var i = d.balls.length - 1, before = i && d.balls[i - 1].innings === b.innings ? d.balls[i - 1].p : null, move = d.model && before !== null ? b.p - before : 0, up = move > 0 ? d.first : d.second;
    $("last-ball").textContent = "Last ball: " + b.text + "." + (Math.round(100 * Math.abs(move)) ? " " + short(up) + " up " + many(Math.round(100 * Math.abs(move)), "point") + "." : d.model ? " It barely moves the match." : "");
  }

  /* The remarks. The board keeps the latest four; all of them are under "Match so far". */
  function drawFriend(d) {
    var said = d.said || [], key = [S.id, said.length, window.innerWidth].join(":");
    if (S.talked === key) return; /* a screen reader hears each remark once */
    S.talked = key;
    $("friend-more").textContent = said.length > 4 ? "All " + said.length + " remarks" : "All remarks";
    $("friend-more").disabled = said.length <= 4;
    [["friend", said.slice(-4)], ["friend-all", said]].forEach(function (a) {
      var box = $(a[0]);
      box.textContent = "";
      if (!said.length) box.appendChild(el("li", "Nothing worth saying yet.", "muted"));
      a[1].slice().reverse().forEach(function (x) {
        var li = el("li"), btn = el("button"), b = d.balls[x.at]; btn.type = "button";
        btn.appendChild(el("span", over(b.n), "when num"));
        btn.appendChild(el("span", x.text, x.rank >= 8 ? "big" : ""));
        btn.setAttribute("aria-label", "Over " + over(b.n) + (b.innings ? " of the chase" : "") + ". " + x.text + " Show on the graph.");
        btn.addEventListener("click", function () { show(x.at); });
        li.appendChild(btn); box.appendChild(li);
      });
    });
    /* The box never grows: what does not fit whole waits under "Match so far". */
    var now = $("friend");
    while (now.children.length > 1 && now.scrollHeight > now.clientHeight) now.removeChild(now.lastChild);
  }
  function show(at) {
    if (!S.data.model) return;
    tab("story"); S.pinned = true; $("scrub").value = at; point(at);
    $("graph").scrollIntoView({ block: "center" });
  }

  function drawTurns(d) {
    var list = $("turns");
    list.textContent = "";
    if (!d.model) return list.appendChild(el("li", d.why, "muted"));
    var overs = [], before = d.start, last = null;
    d.balls.forEach(function (b, i) {
      var key = b.innings * 100 + b.over;
      if (!last || last.key !== key) {
        /* The chase starts from its own first number, not the last ball's. */
        if (b.innings && last && last.key < 100) {
          before = Curve.firstWin(d.model, { innings: 1, n: 0, score: 0, lost: 0, target: b.target });
        }
        last = { key: key, from: before, balls: [] };
        overs.push(last);
      }
      last.balls.push(b);
      last.end = i;
      before = b.p;
    });
    overs.forEach(function (o) { o.move = o.balls[o.balls.length - 1].p - o.from; });
    overs.filter(function (o) { return Math.abs(o.move) >= 0.05; })
      .sort(function (a, b) { return Math.abs(b.move) - Math.abs(a.move); }).slice(0, 4)
      .sort(function (a, b) { return a.key - b.key; }).forEach(function (o) {
        var b = o.balls[o.balls.length - 1], runs = 0, out = 0;
        o.balls.forEach(function (z) { runs += z.runs; out += z.out ? 1 : 0; });
        var up = o.move > 0 ? d.first : d.second;
        var li = el("li"), btn = el("button"); btn.type = "button";
        btn.appendChild(el("span", "+" + Math.round(100 * Math.abs(o.move)), "swing num"));
        var words = el("span");
        words.appendChild(el("b", short(up) + ", over " + b.over + (b.innings ? " of the chase" : "")));
        words.appendChild(el("span", (o.balls[0].bowler ? o.balls[0].bowler.name + ": " : "") + many(runs, "run") + (out ? " and " + many(out, "wicket") : "") + ", leaving " + b.score + "/" + b.lost, "small muted"));
        btn.appendChild(words);
        btn.addEventListener("click", function () { show(o.end); });
        li.appendChild(btn); list.appendChild(li);
      });
    if (!list.children.length) list.appendChild(el("li", "No over has moved the chance by five points yet.", "muted"));
  }

  /* The scoreboard line of the side batting now. */
  function line(d) {
    var at = null;
    d.event.competitions[0].competitors.forEach(function (c) { (c.linescores || []).forEach(function (l) { if (l.isBatting && l.period === d.now.innings + 1) at = l; }); });
    return at;
  }

  /* The next six balls: five boxes of runs, then ten or more, then a wicket, each with its reason. */
  function drawSix(d) {
    var l = line(d), r = d.state === "in" ? Next.read(SIX, SIXMEN, SIXUSUAL, S.league, d) : null, bars = $("six-bars"), b = d.balls[d.balls.length - 1];
    /* The scoreboard is ahead of the ball list: fade the old answer and say so, but move nothing. */
    $("now-part").classList.toggle("stale", !!l && Warn.late(l, d.now));
    d.next = r;
    $("six-title").textContent = r && r.left < 6 ? (r.left === 1 ? "The last ball" : "The last " + r.left + " balls") : "The next six balls";
    if (!slot("six", !!r, d.why ? "This only knows full 20-over games, so it has nothing to say here." : d.closed && !d.now.innings ? "It starts again with the chase." : "A ball is missing from ESPN’s list. It will not guess, so it waits until the list is whole.")) return;
    bars.textContent = "";
    ["0 to 3", "4 to 6", "7 to 9", "10 to 14", "15 or more"].forEach(function (name, i) {
      var p = r.six[i] + r.six[i + 5], u = r.usual.six[i] + r.usual.six[i + 5], row = el("div"), track = el("span", null, "track"), fill = el("i"), mark = el("b");
      fill.style.width = 100 * p + "%"; mark.style.left = 100 * u + "%";
      track.setAttribute("aria-hidden", "true"); track.appendChild(fill); track.appendChild(mark);
      row.appendChild(el("span", name)); row.appendChild(track); row.appendChild(el("span", pct(p), "r"));
      bars.appendChild(row);
    });
    var bowler = r.bowler && b.bowler ? short(b.bowler.name) : "";
    $("six-known").textContent = Next.known(r);
    [["big", "big"], ["fall", "wicket"]].forEach(function (a) {
      $(a[0]).textContent = pct(r[a[1]]);
      $(a[0] + "-usual").textContent = "Usual here: " + pct(r.usual[a[1]]);
      $(a[0] + "-why").textContent = Next.because(r, a[1], bowler);
    });
  }

  /* How likely each kind of ball is, and what it would do to the win chance. */
  function drawNext(d) {
    var b = d.now, on = d.model && d.state === "in" && b.n < 120 && b.lost < 10 && !(b.innings && b.score >= b.target) && !(d.closed && !b.innings), body = $("next"), r = d.next;
    if (!slot("next", !!on, d.why || "Nothing left to bowl.")) return;
    body.textContent = "";
    var chance = function (n, runs, out) {
      var p = Curve.firstWin(d.model, { innings: b.innings, n: b.n + n, score: b.score + runs, lost: b.lost + out, target: b.target });
      return b.innings ? 1 - p : p;
    };
    var now = b.innings ? 1 - b.p : b.p, moves = {}, then = r && Next.after(SIX, r.kinds, chance);
    $("next-side").textContent = short(b.team) + " win";
    [["Dot ball", 1, 0, 0], ["One", 1, 1, 0], ["Two or three", 1, 2, 0], ["Four", 1, 4, 0], ["Six", 1, 6, 0], ["Wicket", 1, 0, 1], ["Wide or no-ball", 0, 1, 0]].forEach(function (a, i) {
      var p = then ? then[i] : chance(a[1], a[2], a[3]), move = moves[a[0]] = 100 * (p - now), tr = el("tr", null, a[3] ? "wkt" : ""), th = el("th", a[0]), td = el("td", pct(p), "r");
      th.scope = "row"; tr.appendChild(th);
      tr.appendChild(el("td", r ? pct(r.ball[i]) : "", "r"));
      td.appendChild(el("span", (Math.abs(move) < 0.05 ? "" : move < 0 ? "−" : "+") + Math.abs(move).toFixed(1), "muted small move"));
      tr.appendChild(td); body.appendChild(tr);
    });
    /* Why: read off the same table, so it cannot disagree with it. */
    var say = [], keep = [["Dot ball", "Even a dot"], ["One", "A one"], ["Two or three", "A two"], ["Four", "A four"], ["Six", "A six"]].filter(function (a) { return moves[a[0]] > -0.05; })[0];
    if (b.innings) say.push(short(b.team) + " need " + ((b.target - b.score) / (120 - b.n)).toFixed(1) + " a ball.");
    if (keep) say.push(keep[1] + " is enough to hold " + (b.innings ? "their" : short(b.team) + "’s") + " chance.");
    if (r) {
      var odd = Next.NAMES.map(function (n, i) { return { n: n, p: r.ball[i], u: r.usual.ball[i] }; }).sort(function (x, y) { return Math.abs(y.p - y.u) - Math.abs(x.p - x.u); })[0];
      say.push(Math.abs(odd.p - odd.u) >= 0.02 ? { "Dot ball": "A dot", One: "A one", "Two or three": "A two or three", Four: "A four", Six: "A six", Wicket: "A wicket", "Wide or no-ball": "An extra" }[odd.n] + " is " + (odd.p > odd.u ? "likelier" : "less likely") + " than usual here (" + pct(odd.u) + "), going by who is in, who is bowling and the score." : "The chances are close to usual for this point.");
    }
    $("next-why").textContent = say.join(" ");
  }

  function drawPeople(d) {
    var b = d.balls[d.balls.length - 1], bat = $("batters"), bowl = $("bowlers");
    bat.textContent = ""; bowl.textContent = "";
    [b.striker, b.other].forEach(function (p, i) {
      if (!p) return;
      var tr = el("tr"), th = el("th", p.name + (b.out && !i ? " (out)" : "")); th.scope = "row";
      tr.appendChild(th); tr.appendChild(el("td", p.runs, "r")); tr.appendChild(el("td", p.faced, "r"));
      bat.appendChild(tr);
    });
    var seen = {}, order = [];
    d.balls.forEach(function (z) {
      if (z.innings !== b.innings || !z.bowler) return;
      var s = seen[z.bowler.id];
      if (!s) { s = seen[z.bowler.id] = { overs: {} }; order.push(s); }
      s.now = z.bowler; s.overs[z.over] = 1;
    });
    order.sort(function (p, q) { return Object.keys(p.overs).length - Object.keys(q.overs).length; });
    order.forEach(function (s) {
      var used = Object.keys(s.overs).length, left = 4 - used, tr = el("tr"), th = el("th", s.now.name);
      th.scope = "row"; tr.appendChild(th);
      tr.appendChild(el("td", s.now.wickets + "/" + s.now.conceded, "r"));
      tr.appendChild(el("td", left <= 0 ? "Bowled out" : s.overs[b.over] ? left + ", on now" : String(left), "r"));
      bowl.appendChild(tr);
    });
  }

  /* The over about to start, or the one in progress: the brain beside the captain. */
  function drawRoom(d) {
    var gap = rest(d), b = gap ? d.now : d.balls[d.balls.length - 1], ends = gap || (b.legal && b.n % 6 === 0), over = ends ? b.over + 1 : b.over, list = [];
    var on = d.model && d.state === "in" && d.now === b && over >= (CAPTAIN[S.league].early ? 1 : 7) && over <= 20 && b.lost < 10 && !(b.innings && b.score >= b.target);
    if (on) list = d.balls.filter(function (z) { return z.innings === b.innings && z.over < over; });
    var ls = Captain.lines(list), t = on ? Captain.tally(ls) : null;
    var names = {}, body = $("room"), now = ends ? null : b.bowler && b.bowler.id, n = over - 1, form = Captain.today(CAPTAIN, ls);
    var field = b.innings ? d.first : d.second, swap = (S.swaps || {})[field] || {}, sheet = Impact.side(S.sheets && S.sheets[field], swap), squad = sheet && sheet.length ? sheet.map(function (q) { names[q.id] = q.name; return q.id; }) : null;
    list.concat(ends ? [] : [b]).forEach(function (z) { if (z.bowler) names[z.bowler.id] = z.bowler.name; });
    if (t && swap.on) t.gone[swap.off.id] = 1;
    var open = !swap.on && swap.options && squad && squad.length <= 11;
    var rows = t && t.done === n ? Captain.board(CAPTAIN, CAPTAIN[S.league], t, squad, form, now, open && ends ? Impact.fresh(b.innings, over) : 0) : null;
    $("room-title").textContent = on ? "Who suits over " + over + "?" : "Who suits the next over?";
    if (!slot("room", !!rows, d.state === "post" ? "The match is over." : d.why ? d.why : over < 7 && !CAPTAIN[S.league].early ? "This starts at over 7. In the Big Bash it did not pass its test for the first six overs." : "Nothing left to bowl, or a ball is missing from the list.")) return;
    body.textContent = "";
    var byId = {};
    rows.forEach(function (e) { byId[e.id] = e; });
    steady("room", S.id + b.innings + ":" + over, rows.map(function (e) { return e.id; })).map(function (k) { return byId[k]; }).forEach(function (e) {
      var other = e.id === "OTHER", tr = el("tr"), th = el("th", other ? "Anyone else" : names[e.id]), used = (t.spells[e.id] || []).length;
      th.scope = "row";
      var note = [other ? "" : used ? 4 - used + " left" : "not used yet", now === e.id || (other && now && !rows.some(function (r) { return r.id === now; })) ? "on now" : ""].filter(Boolean).join(", ");
      if (note) th.appendChild(el("span", note, "muted small sub"));
      tr.appendChild(th);
      tr.appendChild(el("td", other ? "" : !e.known ? "Unknown" : Math.abs(e.now) < 0.05 ? "0.0" : (e.now < 0 ? "−" : "+") + Math.abs(e.now).toFixed(1), "r"));
      tr.appendChild(el("td", pct(e.chance), "r"));
      body.appendChild(tr);
    });
    $("room-plan").textContent = swap.on ? "Impact Player: " + swap.on.name + " came in for " + swap.off.name + ", who is out of the match."
      : squad && squad.length > 11 ? "Someone has been substituted and we could not read who went off, so one of these men may be out of the match."
      : open ? "The Impact Player is still to come, so a new bowler could appear." : "";
  }

  /* The lengths each batter in now scores slowly and quickly from, against pace. */
  function drawBowlTo(d) {
    var b = d.balls[d.balls.length - 1], box = $("bowlto"), field = b.innings ? d.first : d.second;
    var live = d.state === "in" && d.now === b && b.lost < 10 && b.n < (b.limit || 120) && !(b.innings && b.score >= b.target);
    var bats = [b.striker, b.other].filter(function (p) { return p && !(b.out && b.gone && b.gone.id === p.id); });
    var swap = (S.swaps || {})[field], left = BowlTo.can(d.balls, b.innings, Impact.side((S.sheets || {})[field], swap), swap);
    var rows = live ? BowlTo.read(BOWLTO, bats, left) : [];
    if (!slot("bowlto", rows.some(function (r) { return r.slow.length || r.strong.length; }), live ? "Neither batter has a length that stands out, or there are too few balls on record." : "This speaks while two batters are in.")) return;
    box.textContent = "";
    rows.forEach(function (r) {
      var p = el("p"), say = [];
      p.appendChild(el("strong", r.name + ". "));
      if (r.slow.length) say.push("Scores less freely than usual from: " + r.slow.join(", then ") + ".");
      if (r.strong.length) say.push("More freely than usual from: " + r.strong.join(", then ") + ".");
      p.appendChild(document.createTextNode(say.join(" ") || (r.known ? "No length stands out." : "Too few balls on record.")));
      box.appendChild(p);
      if (r.who.length) box.appendChild(el("p", "Bowls " + r.slow[0] + " most: " + r.who.map(function (w) { return w.name + " (" + pct(w.share) + ")"; }).join(" and ") + ". Usual: " + pct(r.usual) + ".", "small muted"));
    });
    $("bowlto-note").textContent = "“Usual” is the batter’s own level, after allowing for how hard each length is to score from. It is for runs, not wickets. Over many batters the gap was about half a run every six balls from 2024 to 2026. For any one batter it is a hint, not a fact.";
  }

  /* Between the innings: nobody has faced a ball of the chase. */
  function rest(d) { return d.now.innings === 1 && !d.now.n && d.now !== d.balls[d.balls.length - 1]; }

  /* The five each side named at the toss, until it has used one. */
  function drawBench(d) {
    var box = $("bench"), b = d.now, all = [], live = d.model && d.state === "in" && (b === d.balls[d.balls.length - 1] || rest(d)) && !(b.innings && (b.score >= b.target || b.lost >= 10));
    box.textContent = "";
    [d.first, d.second].forEach(function (t) { ((S.sheets || {})[t] || []).forEach(function (p) { all.push(p.id); }); });
    if (live) [d.first, d.second].forEach(function (team) {
      var swap = (S.swaps || {})[team], sheet = (S.sheets || {})[team] || [];
      if (!swap || swap.on || !swap.options || swap.options.length < 4 || sheet.length !== 11) return;
      var table = el("table"), body = el("tbody"), head = el("tr"), top = el("thead");
      head.appendChild(el("th", short(team))); head.appendChild(el("th", "How likely", "r"));
      [0, 1].forEach(function (i) { head.children[i].scope = "col"; });
      Impact.ranked(BENCH, swap.options, all, team === d.first).forEach(function (o) {
        var tr = el("tr"), th = el("th", o.name); th.scope = "row";
        tr.appendChild(th); tr.appendChild(el("td", o.word, "r")); body.appendChild(tr);
      });
      top.appendChild(head); table.appendChild(top); table.appendChild(body); box.appendChild(table);
      /* When, not who: every IPL swap from 2023 to 2026. */
      if (!b.innings) box.appendChild(el("p", team === d.first ? "Sides batting first wait for the break or later 75% of the time." : "Sides bowling first keep it for their own innings 69% of the time.", "small muted"));
    });
    slot("bench", !!box.children.length, S.league === "ipl" ? "Both sides have used their Impact Player, or the match is over." : "Only the IPL has an Impact Player.");
  }

  /* Who is still to come and who captains would send. And who suits this phase.
     Not who should come: that is unproven. */
  function drawBatting(d) {
    var b = d.now, last = d.balls[d.balls.length - 1], B = Batting, sheet = Impact.side(S.sheets && S.sheets[b.team], (S.swaps || {})[b.team]), on = d.model && d.state === "in" && b === last && sheet && b.n < 116 && b.lost < 9 && !(b.innings && b.score >= b.target);
    var seen = {}, names = {}, pool = [];
    if (on) {
      d.balls.forEach(function (z) { if (z.innings === b.innings) [z.striker, z.other].forEach(function (p) { if (p) seen[p.id] = 1; }); });
      sheet.forEach(function (p) { names[p.id] = p.name; if (!seen[p.id]) pool.push(p.id); });
    }
    var gone = b.out && b.gone ? b.gone.id : null, stay = on ? [b.other, b.striker].filter(function (p) { return p && p.id !== gone; })[0] : null;
    if (!slot("bat", !!stay && pool.length >= 2, d.state === "post" ? "The match is over." : sheet ? "Not enough batters or balls left to choose from." : "Waiting for the team lists.")) return;
    var p = B.choice(BATTING, pool, { h: B.phase(b.n), lost: Math.max(1, b.lost + (gone ? 0 : 1)), mate: B.who(BATTING, stay.id).h });
    var rows = steady("bat", S.id + b.innings + ":" + b.lost + ":" + B.phase(b.n), pool.slice().sort(function (x, y) { return p[y] - p[x]; }).slice(0, 5)), fit = B.suits(BATTING, p, B.phase(b.n)), body = $("bat"), worth = Captain.worth(Curve, d.model, b);
    body.textContent = "";
    $("bat-title").textContent = gone ? "Who is likely to come in now?" : "If a wicket falls now, who is next?";
    rows.forEach(function (id) {
      var me = BATTING.players[id], tr = el("tr"), th = el("th", names[id]), known = me && me.n >= 10; th.scope = "row";
      tr.appendChild(th);
      tr.appendChild(el("td", known ? String(Math.round(me.pos)) : "", "r"));
      tr.appendChild(el("td", pct(p[id]), "r"));
      tr.appendChild(el("td", !known ? "Unknown" : Math.abs(fit[id]) < 0.05 ? "0.0" : (fit[id] > 0 ? "+" : "−") + Math.abs(fit[id]).toFixed(1), "r"));
      body.appendChild(tr);
    });
    $("bat-note").textContent = "Right now a wicket hurts " + short(b.team) + " about as much as losing " + (worth >= 14.5 ? "15 runs or more" : many(Math.round(worth), "run")) + ".";
  }

  function drawPast(d) {
    var ends = d.balls.filter(function (b) { return b.innings && b.n && b.n % 6 === 0 && b.n >= 36 && b.n < 120 && b.score < b.target && b.lost < 10; });
    var b = d.model && d.state !== "post" ? ends[ends.length - 1] : null;
    $("tally").textContent = "";
    $("past-title").textContent = "Chases like this one";
    if (!b) return ($("past-note").textContent = d.state === "post" ? "This counts past chases while one is on." : "This counts past chases once six overs of a chase have gone.");
    var e = Engine.evidence(d.model.chases, { completed: b.n / 6, score: b.score, wickets: b.lost, target: b.target }), w = e.won;
    $("past-title").textContent = w.matches
      ? w.count + " of " + w.matches + " chases like this were won"
      : "No past chase stood quite here";
    var box = $("tally");
    for (var i = 0; i < w.matches; i++) box.appendChild(el("i", null, i < w.count ? "won" : ""));
    $("past-note").textContent = "As it stood after " + b.n / 6 + " overs: within one wicket and one run an over, " +
      S.league.toUpperCase() + " since " + d.model.chases.since.slice(0, 4) + "." +
      (w.matches && w.matches < 15 ? " A thin sample." : "");
  }

  function drawPre(event) {
    var when = new Date(event.date);
    $("live-title").textContent = short(side(event, 0).team.displayName) + " v " + short(side(event, 1).team.displayName);
    $("live-sub").textContent = when > new Date()
      ? "Starts " + when.toLocaleString([], { weekday: "long", hour: "numeric", minute: "2-digit" }) + " your time. " + (event.competitions[0].status.summary || "")
      : "Waiting for the first ball. " + (event.competitions[0].status.summary || "");
    hide();
  }

  function hide() {
    ["chance-box", "no-model", "over-part", "now-part", "more-part"].forEach(function (k) { $(k).hidden = true; });
  }
  function drawNone(league) {
    S.data = null; S.id = null;
    hide();
    $("match").appendChild(el("option", "None right now"));
    $("live-title").textContent = "No " + (league === "ipl" ? "IPL" : "Big Bash") + " match this week";
    $("live-sub").textContent = "This page picks matches up on the day. Until then, the chase board has famous ones to replay.";
    say("Nothing to follow");
  }

  /* ---------- tabs ---------- */
  var TABS = ["bowling", "batting", "story", "card"];
  function tab(name) {
    S.tab = name;
    TABS.forEach(function (t) {
      var on = t === name;
      $("panel-" + t).hidden = !on;
      $("tab-" + t).setAttribute("aria-selected", String(on)); $("tab-" + t).tabIndex = on ? 0 : -1;
    });
  }
  TABS.forEach(function (t, i) {
    $("tab-" + t).addEventListener("click", function () { S.chose = true; tab(t); });
    $("tab-" + t).addEventListener("keydown", function (e) {
      var to = { ArrowRight: i + 1, ArrowLeft: i + 3, Home: 0, End: 3 }[e.key];
      if (to === undefined) return;
      e.preventDefault(); S.chose = true; tab(TABS[to % 4]); $("tab-" + TABS[to % 4]).focus();
    });
  });

  /* Draw only when the match has moved, so nothing flickers between balls. */
  function draw(always) {
    var d = S.data, l = d.balls.length && line(d), b = d.balls[d.balls.length - 1];
    var key = JSON.stringify([S.id, d.state, d.balls.length, b && [b.n, b.score, b.lost, b.text], l && [l.overs, l.runs, l.wickets], S.sheets, S.swaps, d.winner, d.event.competitions[0].status.summary]);
    if (!always && key === S.drawn) return;
    S.drawn = key;
    if (!d.balls.length) return drawPre(d.event);
    $("live-title").textContent = headline(d);
    $("live-sub").textContent = subline(d);
    $("now-part").hidden = d.state !== "in"; $("more-part").hidden = false;
    if (!S.chose) tab(d.state === "in" ? "bowling" : "story");
    drawChance(d); drawOver(d); drawSix(d); drawNext(d); drawFriend(d); drawGraph(d); drawTurns(d); drawBatting(d); drawRoom(d); drawBowlTo(d); drawBench(d); drawPeople(d); drawPast(d);
  }

  /* ---------- control ---------- */
  function say(text, bad) { $("status").textContent = text; $("status").classList.toggle("bad", !!bad); }
  /* ESPN's servers can serve an old ball list. Compare it with the scoreboard. */
  function behind(d) {
    if (d.state === "pre" || !d.balls.length) return false;
    var b = d.balls[d.balls.length - 1], total = 0;
    d.event.competitions[0].competitors.forEach(function (c) {
      (c.linescores || []).forEach(function (l) { if (l.isBatting) total += Number(l.runs) || 0; });
    });
    var ours = b.innings ? b.target - 1 + b.score : b.score;
    return total - ours > 12;
  }
  function fresh() {
    if (!S.data) return;
    var age = Math.round((Date.now() - S.stamp) / 1000), live = S.data.state === "in";
    if (S.failed) return;
    if (S.behind) return say("The ball-by-ball list is behind the score. Checking again.", true);
    say(live ? "Live, checked " + (age < 5 ? "just now" : age + " seconds ago") : S.data.state === "pre" ? "Not started" : "Finished match");
  }
  function load() {
    var turn = ++S.turn, base = API + SERIES[S.league], id = S.id;
    clearTimeout(S.timer);
    var event = S.events.filter(function (e) { return e.id === id; })[0];
    var state = event && phase(event) !== "post"
      ? get(base + "/scoreboard?t=" + Math.floor(Date.now() / POLL)).then(function (r) {
          return (r.events || []).filter(function (e) { return e.id === id; })[0] || event;
        })
      : Promise.resolve(event);
    var calls = event && phase(event) === "pre" && new Date(event.date) > new Date()
      ? Promise.resolve({ commentary: { items: [] } })
      : get(base + "/playbyplay?event=" + id + "&limit=700&t=" + Math.floor(Date.now() / POLL)).catch(function (e) {
          if (event && phase(event) === "pre") return { commentary: { items: [] } };
          throw e;
        });
    /* Team lists change only when a substitute comes in, so ask now and then, and every
       minute while an Impact Player is still to come. */
    var due = S.sheetOf === id && Object.keys(S.swaps).some(function (t) { return !S.swaps[t].on; }) ? 6e4 : 6e5, stale = S.sheetOf !== id || Date.now() - S.sheetAt > due;
    var teams = stale && event && phase(event) !== "pre"
      ? get(base + "/summary?event=" + id + "&t=" + Math.floor(Date.now() / due)).then(function (r) {
          var o = {};
          (r.rosters || []).forEach(function (t) { o[t.team.displayName] = (t.roster || []).map(function (p) { return { id: p.athlete.id, name: p.athlete.displayName }; }); });
          S.sheetAt = Date.now(); S.sheetOf = id;
          return [o, Impact.read(r, o)];
        }).catch(function () { return S.sheetOf === id ? [S.sheets, S.swaps] : [{}, {}]; })
      : Promise.resolve(S.sheetOf === id ? [S.sheets, S.swaps] : [{}, {}]);
    return Promise.all([state, calls, teams]).then(function (r) {
      if (turn !== S.turn) return;
      S.sheets = r[2][0]; S.swaps = r[2][1];
      S.events = S.events.map(function (e) { return e.id === id ? r[0] : e; });
      S.data = build(r[0], (r[1].commentary || {}).items || []);
      S.stamp = Date.now(); S.failed = false; S.behind = behind(S.data);
      draw(); fresh();
      if (S.data.state !== "post") S.timer = setTimeout(load, POLL);
    }, function () {
      if (turn !== S.turn) return;
      S.failed = true;
      say("Can’t reach the score feed. Trying again in 15 seconds.", true);
      S.timer = setTimeout(load, POLL);
    });
  }
  function choose(id) {
    S.id = id; S.at = null; S.pinned = false; S.chose = false; S.drawn = null; S.order = {};
    /* The match before must not sit under the new one's name while it loads. */
    S.data = null; hide(); $("live-title").textContent = "Loading the match"; $("live-sub").textContent = "";
    $("match").value = id;
    try { history.replaceState(null, "", "#" + S.league + "/" + id); } catch (e) { /* some previews block this */ }
    say("Loading the match");
    return load();
  }
  function open(league, wanted) {
    S.league = league; S.id = null; S.turn++; clearTimeout(S.timer);
    $("league").value = league;
    say("Looking for matches");
    findMatches(league).then(function (events) {
      if (S.league !== league) return;
      S.events = events;
      var pick = $("match");
      pick.textContent = "";
      events.forEach(function (e) {
        var o = el("option", (phase(e) === "in" ? "Live: " : "") + short(side(e, 0).team.displayName) + " v " + short(side(e, 1).team.displayName) + ", " + new Date(e.date).toLocaleDateString([], { day: "numeric", month: "short" }));
        o.value = e.id; pick.appendChild(o);
      });
      if (!events.length) return drawNone(league);
      var by = function (s) { return events.filter(function (e) { return phase(e) === s; }); };
      var start = events.filter(function (e) { return e.id === wanted; })[0] || by("in")[0] ||
        by("pre").filter(function (e) { return new Date(e.date) - Date.now() < 36e5; })[0] || by("post")[0] || events[0];
      choose(start.id);
    }, function () {
      say("Can’t reach the score feed. Trying again in 15 seconds.", true);
      S.timer = setTimeout(function () { open(league, wanted); }, POLL);
    });
  }

  $("friend-more").addEventListener("click", function () { S.chose = true; tab("story"); $("all-remarks").scrollIntoView({ block: "start" }); $("all-remarks").focus({ preventScroll: true }); });
  $("league").addEventListener("change", function () { open(this.value); });
  $("match").addEventListener("change", function () { choose(this.value); });
  $("scrub").addEventListener("input", function () { S.pinned = Number(this.value) < Number(this.max); point(Number(this.value)); });
  $("graph").addEventListener("pointermove", function (e) {
    var d = S.data, r = this.getBoundingClientRect(), v = this.viewBox.baseVal;
    if (!d || !d.model) return;
    var at = 240 * ((e.clientX - r.left) * v.width / r.width - 44) / (v.width - 52), best = 0;
    d.balls.forEach(function (b, i) { if (b.innings * 120 + b.n <= at) best = i; });
    S.pinned = best < d.balls.length - 1; $("scrub").value = best; point(best);
  });
  document.addEventListener("visibilitychange", function () {
    if (document.hidden) clearTimeout(S.timer);
    else if (S.id && !(S.data && S.data.state === "post")) load();
  });
  var wide = window.innerWidth < 640;
  window.addEventListener("resize", function () {
    if (S.data && wide !== window.innerWidth < 640) { wide = !wide; draw(true); }
  });
  setInterval(fresh, 5000);
  var hash = location.hash.slice(1).split("/");
  open(SERIES[hash[0]] ? hash[0] : "bbl", hash[1]);
})();
