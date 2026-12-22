/* node website/test/curve-parity.js : browser curve against Python, plus cricket sense. */
const fs = require("fs"), path = require("path"), assert = require("assert");
const load = (f, v) => new Function(fs.readFileSync(path.join(__dirname, "..", f), "utf8") + ";return " + v)();
const LIVE = load("data/live-data.js", "LIVE"), cases = load("test/curve-vectors.js", "CURVE_VECTORS");
const { firstWin } = require("../js/curve.js");
let worst = 0, grid = 0;
for (const c of cases) {
  const [innings, n, score, lost, target] = c.state;
  worst = Math.max(worst, Math.abs(firstWin(LIVE[c.league], { innings, n, score, lost, target }) - c.p));
}
assert(worst < 1e-12, `largest difference ${worst}`);
for (const m of Object.values(LIVE))
  for (const innings of [0, 1])
    for (const target of innings ? [130, 160, 190, 230] : [null])
      for (let n = 1; n < 120; n++)
        for (let lost = 0; lost < 9; lost++)
          for (let score = Math.floor(n * 0.5); score < Math.min(target ? target - 2 : 400, n * 2.4 + 6); score += 6) {
            const sign = innings ? -1 : 1, p = (ds, dw) => sign * firstWin(m, { innings, n, score: score + ds, lost: lost + dw, target });
            assert(p(1, 0) >= p(0, 0) - 1e-12, `a run hurt: ${[innings, n, score, lost, target]}`);
            assert(p(0, 1) <= p(0, 0) + 1e-12, `a wicket helped: ${[innings, n, score, lost, target]}`);
            grid++;
          }
console.log(`${cases.length} states agree, largest difference ${worst.toExponential(1)}. ${grid} states pass the run and wicket checks.`);
