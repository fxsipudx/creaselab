/* What the live page's brain says about the next six balls, for companion/sixes.py. It runs the
   page's own code, so the log cannot drift from the page. ESPN's ball list comes in on stdin;
   one line of JSON goes out, or null when the page would say nothing. */
const fs = require("fs"), path = require("path"), site = path.join(__dirname, "../website");
const load = (f, v) => new Function(fs.readFileSync(path.join(site, f), "utf8") + ";return " + v)();
const Balls = require(site + "/js/balls.js"), Curve = require(site + "/js/curve.js"), Next = require(site + "/js/next.js");
const LIVE = load("data/live-data.js", "LIVE"), SIX = load("data/six-model.js", "SIX"), MEN = load("data/six-men.js", "SIXMEN"), USUAL = load("data/six-usual.js", "SIXUSUAL");
const q = JSON.parse(fs.readFileSync(0, "utf8")), d = Balls.match(Balls.read(q.items), q.teams, LIVE[q.league], Curve, q.note);
d.state = "in";
const r = Next.read(SIX, MEN, USUAL, q.league, d, false), round = (v) => v.map((p) => Number(p.toFixed(5)));
console.log(JSON.stringify(r && { innings: r.x.innings + 1, legal: r.x.legal_bowled, score: r.x.score, wickets: r.x.wickets, left: r.left, six: round(r.six), over: round(r.over), ball: round(r.ball), usual: r.usual.six, tilt: MEN.tilt.board, x: r.x }));
