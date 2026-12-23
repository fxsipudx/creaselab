"""Data for the next-six-balls brain on the live page.

    PYTHONPATH=.:judge python -m companion.six         # run companion.six_model first
    PYTHONPATH=.:judge python -m companion.six usual   # only what is usual
    PYTHONPATH=.:judge python -m companion.six men     # only the players and the lean for the first six overs

The brain passed docs/research/next-six.md and is refitted here on every season. This file
adds who the players are, what is usual at each point of an innings, and the test cases.
"""

import json
import pickle
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np

from companion import ratings
from companion.captain import espn

ROOT = Path(__file__).resolve().parent.parent
SINCE = (2025, 2024)  # "usual" is IPL and BBL seasons from these: scoring has risen fast, so older ones mislead


def recent(since="2025-01-01"):
    """Men who have played in any of the 14 competitions since."""
    out = set()
    for _, path in ratings.archives():
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if name.endswith(".json"):
                    info = json.loads(z.read(name))["info"]
                    if info["gender"] == "male" and info["dates"][0] >= since:
                        out |= {info["registry"]["people"][p] for side in info["players"].values() for p in side}
    return out


def men(plain, style, known, ids, keep):
    """What six_table.py looks up for each player: hand and bowling kind, then ratings as whole numbers.

    Runs are in ten-thousandths, wickets in hundred-thousandths. Batting: by phase from the plain fit,
    then against pace and spin. Bowling: by phase from the plain and the style fit, then to each hand.
    """
    whole = lambda t, name, k: [round(float(v) * (1e4 if name.endswith("runs") else 1e5)) for v in t[name][k]]
    out = {}
    for p, k in plain["players"].items():
        if p not in keep or p not in ids:
            continue
        hand, sort = known.get(p, (0, None))
        both = lambda t, f: whole(t, f + "_runs", k) + whole(t, f + "_out", k)
        out[ids[p]] = [hand, -1 if sort is None else sort,
                       both(plain, "bat") + both(style, "batkind") if plain["bat_balls"][k] else 0,
                       both(plain, "bowl") + both(style, "bowl") + both(style, "bowlhand") if plain["bowl_balls"][k] else 0]
    kinds = [[[[round(float(v), 5) for v in h] for h in s] for s in style["kind_" + f]] for f in ("runs", "out")]
    return dict(kind=kinds, men=out)


PICK = """const fs = require("fs"), Six = require("./website/js/six.js"), D = new Function(fs.readFileSync("website/data/six-model.js", "utf8") + ";return SIX")();
const big = (p) => p[3] + p[4] + p[8] + p[9], out = (p) => p[5] + p[6] + p[7] + p[8] + p[9], q = JSON.parse(fs.readFileSync(0, "utf8"));
console.log(JSON.stringify(q.map(({ usual, rows }) => {
  const far = rows.map((r) => { const p = Six.predict(D, Object.fromEntries(Six.columns.map((c, i) => [c, r[i]]))).six; return Math.abs(big(p) - big(usual)) + Math.abs(out(p) - out(usual)); });
  return far.indexOf(Math.min(...far));
})));"""


def usual(t):
    """For each legal ball of an innings: the ten chances, the seven for the next ball, and one ordinary moment.

    That moment is a real row: of the 40 nearest the average at that ball, the one for which the page's brain says
    most nearly what is usual. The page explains a forecast by walking from it."""
    import next1
    import six_ball
    import six_chain

    cols, ids = t["cols"], t["ids"]
    year = np.array([i[2] for i in ids])
    X, Y = t["X"], t["Y"]
    box = next1.box(Y[:, 0], Y[:, 1])
    ball = six_ball.TO[six_chain.classes(Y, t["ycols"])]
    use = json.loads(subprocess.run(["node", "-p", 'JSON.stringify(require("./website/js/six.js").columns)'], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
    C = {c: X[:, cols.index(c)] for c in use}
    x = np.column_stack([C[c] for c in use]).astype(float)
    n, chances, nexts, ask = C["legal_bowled"], [], [], []
    for league in (0, 1):
        for innings in (0, 1):
            old = C["innings"] == innings
            new = old & (year >= SINCE[league]) & (C["league"] == league)
            shape, after = [], []
            for at_ball in range(120):
                # Nearby balls share, but not at the start or the end, where every ball differs.
                wide = min(6, at_ball + 1) if at_ball < 114 else 1
                w = np.maximum(0, 1 - np.abs(n - at_ball) / wide) * ((n < 114) == (at_ball < 114))
                for out, seen, size in ((shape, box, 10), (after, ball, 7)):
                    # All seasons count as five more matches, so what has not happened lately is rare, not impossible.
                    one, all_ = (np.bincount(seen[k], weights=w[k], minlength=size) for k in (new, old))
                    p = (one + 5 * all_ / all_.sum()) / (one.sum() + 5)
                    out.append([round(float(v), 5) for v in p])
                here = np.flatnonzero(new & (n == at_ball) & (C["over_balls"] == at_ball % 6) & (C["over_begun"] == (at_ball % 6 > 0)) & (C["free_hit"] == 0) & ((C["new_batter_unknown"] == 0) | (at_ball == 0)))
                z = (x[here] - x[here].mean(0)) / np.maximum(x[here].std(0), 1e-6)
                ask.append(dict(usual=shape[-1], rows=x[here[np.argsort((z**2).sum(1))[:40]]].tolist()))
            chances.append(shape)
            nexts.append(after)
    pick = lambda part: json.loads(subprocess.run(["node", "-e", PICK], cwd=ROOT, input=json.dumps(part), capture_output=True, text=True, check=True).stdout)
    with ThreadPoolExecutor(3) as pool:
        got = sum(pool.map(pick, (ask[:160], ask[160:320], ask[320:])), [])
    row = [[round(v, 4) for v in a["rows"][k]] for a, k in zip(ask, got)]
    return dict(cols=use, chances=chances, ball=nexts, typical=[row[k:k + 120] for k in range(0, 480, 120)], since=SINCE)


def write(path, name, value):
    text = json.dumps(value, separators=(",", ":"), allow_nan=False)
    (ROOT / path).write_text(f"var {name}={text};\n")
    print(path, len(text) // 1024, "KB")


def main():
    if "men" not in sys.argv:
        with open(ROOT / "leap-results/next6.pkl", "rb") as f:
            write("website/data/six-usual.js", "SIXUSUAL", usual(pickle.load(f)))
    if "usual" in sys.argv:
        return
    # How far the last 100 matches ran ahead of the brain, and of the scoreboard-only one it is judged against.
    import six_start

    tilt = {name: six_start.today(pickle.loads((ROOT / f"leap-results/next6-{name}.pkl").read_bytes())) for name in ("page", "board")}
    today, ids, balls, known = date.today().isoformat(), espn(), ratings.Balls(), ratings.styles()
    plain, style = ratings.fit(balls, today), ratings.fit(balls, today, style=ratings.style_arrays(balls, known))
    write("website/data/six-men.js", "SIXMEN", dict(built=today, tilt=tilt, **men(plain, style, known, ids, recent())))


if __name__ == "__main__":
    main()
