/* What the live page would say about the next over, for companion/warned.py. It runs the
   page's own code, so the log cannot drift from the page. ESPN's ball list and match
   summary come in on stdin; one line of JSON goes out. */
const fs = require("fs"), path = require("path"), site = path.join(__dirname, "../website");
const load = (f, v) => new Function(fs.readFileSync(path.join(site, f), "utf8") + ";return " + v)();
const Balls = require(site + "/js/balls.js"), Impact = require(site + "/js/impact.js"), Curve = require(site + "/js/curve.js"), Warn = require(site + "/js/warn.js");
const W = load("data/warn-data.js", "WARN"), B = load("data/batting-data.js", "BATTING"), LIVE = load("data/live-data.js", "LIVE");
const q = JSON.parse(fs.readFileSync(0, "utf8")), sheets = {};
((q.summary || {}).rosters || []).forEach((t) => { sheets[t.team.displayName] = (t.roster || []).map((p) => ({ id: p.athlete.id, name: p.athlete.displayName })); });
const swaps = Impact.read(q.summary || {}, sheets), d = Balls.match(Balls.read(q.items), q.teams, LIVE[q.league], Curve, q.note);
const sheet = Impact.side(sheets[d.first], swaps[d.first]), said = d.model && !d.closed ? Warn.read(W, B, q.league, d, sheet) : null;
const a = said && Warn.moment(B, q.league, d, sheet);
console.log(JSON.stringify(said && Object.assign(said, { gap: Warn.gap(W, a), usual: W.rate[q.league][a.n], moment: a, sheet: (sheet || []).length })));
