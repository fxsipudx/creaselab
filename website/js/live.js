(function () {
  "use strict";
  var API = "https://site.api.espn.com/apis/site/v2/sports/cricket/";
  var SERIES = { bbl: 8044, ipl: 8048 };
  var POLL = 15000;
  var $ = function (id) { return document.getElementById(id); };
  var S = { league: "bbl", id: null, events: [], balls: [], data: null, at: null, pinned: false, timer: 0, stamp: 0, turn: 0 };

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
    d.said = Friend.talk(d, FRIEND, { short: short, start: Balls.chaseStart(Curve), evidence: Engine.evidence, captain: Object.assign({ data: CAPTAIN }, Captain), curve: Curve, batting: Object.assign({ data: BATTING }, Batting), sheets: S.sheets });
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
    if (b.n >= 120 || b.lost >= 10) return need === 1 ? "Scores level" : short(d.first) + " have won";
    return short(d.second) + " need " + need + " off " + (120 - b.n);
  }
  function subline(d) {
    var b = d.now;
    if (d.state === "post") return d.event.competitions[0].status.summary || "";
    if (!b.innings) {
      return "After " + over(b.n) + " overs, " + many(10 - b.lost, "wicket") + " left." +
        (d.model ? " Heading for about " + Math.round(Curve.projected(d.model, b)) + ". A recent average first innings is " + Math.round(d.model.par) + "." : "");
    }
    var balls = 120 - b.n, need = b.target - b.score;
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
    $("graph-part").hidden = !d.model;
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

  /* The friend's remarks, newest first. New ones are announced; old ones stay put. */
  function drawFriend(d) {
    var box = $("friend"), said = d.said || [], shown = S.all ? said : said.slice(-6);
    $("friend-part").hidden = !said.length;
    $("friend-more").hidden = said.length <= 6;
    $("friend-more").textContent = S.all ? "Show the latest only" : "Show all " + said.length + " remarks";
    var key = S.id + ":" + S.all + ":" + said.length;
    if (S.talked === key) return;
    S.talked = key;
    box.textContent = "";
    shown.slice().reverse().forEach(function (x) {
      var li = el("li"), btn = el("button"); btn.type = "button";
      var b = d.balls[x.at];
      btn.appendChild(el("span", over(b.n), "when num"));
      btn.appendChild(el("span", x.text, x.rank >= 8 ? "big" : ""));
      btn.setAttribute("aria-label", "Over " + over(b.n) + (b.innings ? " of the chase" : "") + ". " + x.text + " Show on the graph.");
      btn.addEventListener("click", function () { if (!d.model) return; S.pinned = true; $("scrub").value = x.at; point(x.at); $("graph").scrollIntoView({ block: "center" }); });
      li.appendChild(btn); box.appendChild(li);
    });
  }

  function drawTurns(d) {
    var list = $("turns");
    list.textContent = "";
    $("turns-part").hidden = !d.model;
    if (!d.model) return;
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
        btn.addEventListener("click", function () { S.pinned = true; $("scrub").value = o.end; point(o.end); $("graph").scrollIntoView({ block: "center" }); });
        li.appendChild(btn); list.appendChild(li);
      });
    if (!list.children.length) list.appendChild(el("li", "No over has moved the chance by five points yet.", "muted"));
  }

  function drawNext(d) {
    var b = d.now, on = d.model && d.state !== "post" && b.n < 120 && b.lost < 10 && !(b.innings && b.score >= b.target);
    $("next-part").hidden = !on;
    if (!on) return;
    var body = $("next");
    body.textContent = "";
    var chance = function (runs, out) {
      var p = Curve.firstWin(d.model, { innings: b.innings, n: b.n + 1, score: b.score + runs, lost: b.lost + out, target: b.target });
      return b.innings ? 1 - p : p;
    };
    var now = b.innings ? 1 - b.p : b.p;
    $("next-title").textContent = "What the next ball does for " + short(b.team);
    [["Dot ball", 0, 0], ["One run", 1, 0], ["Four", 4, 0], ["Six", 6, 0], ["Wicket", 0, 1]].forEach(function (a) {
      var p = chance(a[1], a[2]), move = 100 * (p - now), tr = el("tr"), th = el("th", a[0]);
      th.scope = "row";
      tr.appendChild(th);
      tr.appendChild(el("td", pct(p), "r"));
      tr.appendChild(el("td", (move < 0 ? "−" : "+") + Math.abs(move).toFixed(1), "r"));
      body.appendChild(tr);
    });
  }

  function drawPeople(d) {
    var b = d.balls[d.balls.length - 1], bat = $("batters"), bowl = $("bowlers");
    bat.textContent = ""; bowl.textContent = "";
    var live = d.state !== "post" && d.now === b;
    $("people-part").hidden = !live;
    if (!live) return;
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
    var b = d.balls[d.balls.length - 1], ends = b.legal && b.n % 6 === 0, over = ends ? b.over + 1 : b.over, list = [];
    var on = d.model && d.state === "in" && d.now === b && over >= 7 && over <= 20 && b.lost < 10 && !(b.innings && b.score >= b.target);
    if (on) list = d.balls.filter(function (z) { return z.innings === b.innings && z.over < over; });
    var ls = Captain.lines(list), t = on && list.length ? Captain.tally(ls) : null, p = t && t.done === over - 1 ? Captain.pick(CAPTAIN[S.league], t) : null;
    $("room-part").hidden = !p;
    if (!p) return;
    var was = list[list.length - 1], s = { innings: was.innings, n: was.n, score: was.score, lost: was.lost, target: was.target };
    var names = {}, body = $("room"), now = ends ? null : b.bowler && b.bowler.id, n = over - 1, form = Captain.today(CAPTAIN, ls), value = Captain.worth(Curve, d.model, s), best = Captain.solve(CAPTAIN, t, value, form);
    list.forEach(function (z) { if (z.bowler) names[z.bowler.id] = z.bowler.name; });
    var rows = Captain.able(t).map(function (q) {
      var e = Captain.effect(CAPTAIN, q, n, t.pair, form[q]);
      e.id = q; e.miss = best.miss(q);
      return e;
    }).sort(function (x, y) { return y.known - x.known || x.miss - y.miss; });
    body.textContent = "";
    $("room-title").textContent = ends ? "Who should bowl over " + over + "?" : "Over " + over + ": was it the right call?";
    rows.concat({ id: "OTHER" }).forEach(function (e) {
      var other = e.id === "OTHER", tr = el("tr"), th = el("th", other ? "Someone new" : names[e.id]), left = other ? 0 : 4 - t.spells[e.id].length;
      th.scope = "row";
      var note = [other ? "" : left + " left", now === e.id || (other && now && !(now in t.spells)) ? "on now" : ""].filter(Boolean).join(", ");
      if (note) th.appendChild(el("span", note, "muted small sub"));
      tr.appendChild(th);
      tr.appendChild(el("td", !e.known ? "Unknown" : e.miss < 0.05 ? "Best" : "+" + e.miss.toFixed(1), "r"));
      tr.appendChild(el("td", e.known ? (e.runs < 0 ? "−" : "+") + Math.abs(e.runs).toFixed(1) : "", "r"));
      tr.appendChild(el("td", e.known ? pct(Captain.odds(CAPTAIN.wicket[Captain.phase(n)], e.lift)) : "", "r"));
      tr.appendChild(el("td", pct(p[e.id]), "r"));
      body.appendChild(tr);
    });
    var sure = best.overs.every(function (o) { return (CAPTAIN.players[o.bowler] || {}).wr; });
    $("room-plan").textContent = sure ? "Best way to use the rest: " + best.overs.map(function (o) { return o.over + " " + short(names[o.bowler]); }).join(", ") + "." : "";
  }

  /* Who is still to come, who captains would send, and what each adds by the end. */
  function drawBatting(d) {
    var b = d.now, last = d.balls[d.balls.length - 1], B = Batting, sheet = S.sheets && S.sheets[b.team], on = d.model && d.state === "in" && b === last && sheet && b.n < 116 && b.lost < 9 && !(b.innings && b.score >= b.target);
    var seen = {}, names = {}, pool = [];
    if (on) {
      d.balls.forEach(function (z) { if (z.innings === b.innings) [z.striker, z.other].forEach(function (p) { if (p) seen[p.id] = 1; }); });
      sheet.forEach(function (p) { names[p.id] = p.name; if (!seen[p.id]) pool.push(p.id); });
    }
    var gone = b.out && b.gone ? b.gone.id : null, stay = on ? [b.other, b.striker].filter(function (p) { return p && p.id !== gone; })[0] : null;
    $("bat-part").hidden = !stay || pool.length < 2;
    if ($("bat-part").hidden) return;
    var p = B.choice(BATTING, pool, { h: B.phase(b.n), lost: Math.max(1, b.lost + (gone ? 0 : 1)), mate: B.who(BATTING, stay.id).h });
    var rows = B.solve(BATTING, S.league, b.n, stay.id, stay.faced || 0, pool), body = $("bat"), worth = Captain.worth(Curve, d.model, b);
    body.textContent = "";
    $("bat-title").textContent = gone ? "Who should come in now?" : "If a wicket falls now, who is next?";
    rows.forEach(function (r) {
      var me = BATTING.players[r.id], tr = el("tr"), th = el("th", names[r.id]), known = me && me.n >= 10; th.scope = "row";
      tr.appendChild(th);
      tr.appendChild(el("td", known ? String(Math.round(me.pos)) : "", "r"));
      tr.appendChild(el("td", !known ? "Unknown" : r.miss < 0.05 ? "Best" : "−" + r.miss.toFixed(1), "r"));
      tr.appendChild(el("td", pct(p[r.id]), "r"));
      body.appendChild(tr);
    });
    $("bat-note").textContent = "Right now a wicket hurts " + short(b.team) + " about as much as losing " + (worth >= 14.5 ? "15 runs or more" : many(Math.round(worth), "run")) + (worth <= 4 ? ", so the risk is cheap." : worth >= 11 ? ", so patience pays." : ".");
  }

  function drawPast(d) {
    var ends = d.balls.filter(function (b) { return b.innings && b.n && b.n % 6 === 0 && b.n >= 36 && b.n < 120 && b.score < b.target && b.lost < 10; });
    var b = d.model && d.state !== "post" ? ends[ends.length - 1] : null;
    $("past-part").hidden = !b;
    if (!b) return;
    var e = Engine.evidence(d.model.chases, { completed: b.n / 6, score: b.score, wickets: b.lost, target: b.target }), w = e.won;
    $("past-title").textContent = w.matches
      ? w.count + " of " + w.matches + " chases like this were won"
      : "No past chase stood quite here";
    var box = $("tally");
    box.textContent = "";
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
    ["chance-box", "friend-part", "no-model", "graph-part", "turns-part", "next-part", "people-part", "past-part", "room-part", "bat-part"].forEach(function (k) { $(k).hidden = true; });
  }
  function drawNone(league) {
    S.data = null; S.id = null;
    hide();
    $("match").appendChild(el("option", "None right now"));
    $("live-title").textContent = "No " + (league === "ipl" ? "IPL" : "Big Bash") + " match this week";
    $("live-sub").textContent = "This page picks matches up on the day. Until then, the chase board has famous ones to replay.";
    say("Nothing to follow");
  }

  function draw() {
    var d = S.data;
    if (!d.balls.length) return drawPre(d.event);
    $("live-title").textContent = headline(d);
    $("live-sub").textContent = subline(d);
    drawChance(d); drawFriend(d); drawGraph(d); drawTurns(d); drawNext(d); drawBatting(d); drawRoom(d); drawPeople(d); drawPast(d);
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
    /* Team lists change only when a substitute comes in, so ask now and then. */
    var stale = S.sheetOf !== id || Date.now() - S.sheetAt > 6e5;
    var teams = stale && event && phase(event) !== "pre"
      ? get(base + "/summary?event=" + id + "&t=" + Math.floor(Date.now() / 6e5)).then(function (r) {
          var o = {};
          (r.rosters || []).forEach(function (t) { o[t.team.displayName] = (t.roster || []).map(function (p) { return { id: p.athlete.id, name: p.athlete.displayName }; }); });
          S.sheetAt = Date.now(); S.sheetOf = id;
          return o;
        }).catch(function () { return S.sheetOf === id ? S.sheets : {}; })
      : Promise.resolve(S.sheetOf === id ? S.sheets : {});
    return Promise.all([state, calls, teams]).then(function (r) {
      if (turn !== S.turn) return;
      S.sheets = r[2];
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
    S.id = id; S.at = null; S.pinned = false; S.all = false;
    $("match").value = id;
    try { history.replaceState(null, "", "#" + S.league + "/" + id); } catch (e) { /* some previews block this */ }
    say("Loading the match");
    return load();
  }
  function open(league, wanted) {
    S.league = league; S.turn++; clearTimeout(S.timer);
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

  $("friend-more").addEventListener("click", function () { S.all = !S.all; drawFriend(S.data); });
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
    else if (S.data && S.data.state !== "post") load();
  });
  var wide = window.innerWidth < 640;
  window.addEventListener("resize", function () {
    if (S.data && wide !== window.innerWidth < 640) { wide = !wide; draw(); }
  });
  setInterval(fresh, 5000);
  var hash = location.hash.slice(1).split("/");
  open(SERIES[hash[0]] ? hash[0] : "bbl", hash[1]);
})();
