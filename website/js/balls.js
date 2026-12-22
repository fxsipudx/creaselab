/* Reads ESPN's ball list into plain states. Shared by the page and its tests. */
(function (root) {
  "use strict";
  /* Checked by eye on 22 of the 705 drops it finds in past commentary. */
  var DROP = /^.{0,45}?\bdropped\s*[!?.]|\bdropped (?:by [A-Z]|(?:a|the) (?:catch|sitter|dolly))|\bhas dropped (?:him|[A-Z])|\bshells a\b|\bputs (?:him|it) down[!.]/;
  var NOT = /(?:chances?|catch(?:es)?|times?|was|been) dropped|dropped (?:over|in|into|short)/i;
  function dropped(text, kind) {
    var t = String(text || ""), low = t.charAt(0).toLowerCase() + t.slice(1);
    return (DROP.test(t) || DROP.test(low)) && !NOT.test(t) && kind !== "four" && kind !== "six";
  }
  function person(x) {
    return x && x.athlete && x.athlete.id
      ? { id: x.athlete.id, name: x.athlete.displayName, runs: x.totalRuns, faced: x.faced } : null;
  }
  function read(items) {
    var seen = {}, prev = {};
    return items.filter(function (i) {
      if (seen[i.sequence] || !i.innings || i.period > 2) return false;
      seen[i.sequence] = 1;
      return true;
    }).sort(function (a, b) { return a.sequence - b.sequence; }).map(function (i) {
      var x = i.dismissal || {}, n = i.innings.balls, before = prev[i.period] || 0, how = String(x.type || "").toLowerCase();
      var striker = person(i.batsman), other = person(i.otherBatsman), gone = x.batsman && x.batsman.athlete ? x.batsman.athlete.id : null;
      prev[i.period] = n;
      return {
        innings: i.period - 1, n: n, legal: n > before, score: i.innings.runs, lost: i.innings.wickets,
        target: i.innings.target || null, limit: i.innings.ballLimit, over: i.over.number,
        runs: i.scoreValue, batRuns: i.batsman ? i.batsman.runs || 0 : 0,
        out: !!x.dismissal && !/retired (?:hurt|not out)/.test(how), credit: !/run ?out|obstruct|retired|timed/.test(how),
        gone: other && gone === other.id ? other : striker, team: i.team.displayName,
        text: i.shortText || "", words: i.text || "", drop: dropped(i.text, i.playType.description), kind: i.playType.description,
        striker: striker, other: other,
        bowler: i.bowler && i.bowler.athlete && i.bowler.athlete.id
          ? { id: i.bowler.athlete.id, name: i.bowler.athlete.displayName, overs: i.bowler.overs, conceded: i.bowler.conceded, wickets: i.bowler.wickets } : null
      };
    });
  }
  /* The match so far, with a win chance on every ball. */
  function match(balls, names, model, Curve, summary) {
    var d = { balls: balls, names: names, why: "" };
    if (!balls.length) return d;
    var one = balls.filter(function (b) { return !b.innings; }), two = balls.filter(function (b) { return b.innings; }), end = one[one.length - 1];
    var other = function (n) { return names[0] === n ? names[1] : names[0]; };
    d.first = end ? end.team : other(two[0].team);
    d.second = end ? other(end.team) : two[0].team;
    d.limit = balls[balls.length - 1].limit || 120;
    if (!end) {
      d.why = "The feed has not sent the first innings, so there is no win chance.";
      d.closed = true;
      d.now = balls[balls.length - 1];
      return d;
    }
    if (balls.some(function (b) { return b.limit !== 120; }) || (two.length && two[0].target !== end.score + 1) || /DLS|D\/L|reduced|revised/i.test(summary || "")) {
      d.why = "This match was shortened or had its target revised. The model only knows full 20-over games, so there is no win chance.";
    } else {
      balls.forEach(function (b) { b.p = Curve.firstWin(model, b); });
      d.model = model;
      d.start = Curve.firstWin(model, { innings: 0, n: 0, score: 0, lost: 0, target: null });
    }
    d.closed = two.length > 0 || end.lost >= 10 || end.n >= d.limit;
    d.now = balls[balls.length - 1];
    if (d.closed && !two.length) {
      d.now = { innings: 1, n: 0, score: 0, lost: 0, target: end.score + 1, team: d.second, limit: d.limit, over: 0, text: "Innings break" };
      if (!d.why) d.now.p = Curve.firstWin(model, d.now);
    }
    return d;
  }
  function chaseStart(Curve) {
    return function (d, target) { return Curve.firstWin(d.model, { innings: 1, n: 0, score: 0, lost: 0, target: target }); };
  }
  /* "Chennai Super Kings" to "Super Kings", "Sydney Sixers" to "Sixers". */
  function short(name) {
    var two = { "Super Kings": 1, "Knight Riders": 1, "Super Giants": 1 }, w = name.split(" "), tail = w.slice(-2).join(" ");
    return two[tail] ? tail : w[w.length - 1];
  }
  var api = { read: read, match: match, chaseStart: chaseStart, short: short, dropped: dropped };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Balls = api;
})(this);
