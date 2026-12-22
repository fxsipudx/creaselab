"""Build the live page's model and past-chase file.

    python -m companion.export            # uses today's date

Fits use calendar years before today's. Run it again after 31 December and
after refreshing an archive, so the scoring level stays current.
"""

import argparse
import json
import random
import zipfile
from datetime import date
from pathlib import Path

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import scoreboard
from companion import curve, lite
from cricket import load
from tactical_rules import profile
from tactical_stats import observation

ROOT = Path(__file__).resolve().parent.parent
# Rules windows for matched chases. Earlier seasons were played under other rules.
EVIDENCE_DAY = {"bbl": "2026-12-22", "ipl": "2026-05-31"}


def packed(fitted):
    scaler, logit = fitted
    return dict(
        mean=scaler.mean_.tolist(),
        scale=scaler.scale_.tolist(),
        coef=logit.coef_[0].tolist(),
        intercept=float(logit.intercept_[0]),
    )


def simple(matches, year):
    """The run-rate baseline from curve_study, one small fit per checkpoint."""
    rows = {p: [] for p in scoreboard.POINTS}
    for _, m in matches:
        if int(m["info"]["dates"][0][:4]) >= year or not m["innings"]:
            continue
        y = curve.label(m)
        for s in scoreboard.checkpoints(m) if y is not None else ():
            done = 0 if s["point"] == "break" else 6 * int(s["point"][5:])
            rate = (s["target"] - s["score"]) / (120 - done) if s["target"] else s["score"] / done
            rows[s["point"]].append(([rate, s["wickets"], 120 - done], y))
    return {
        p: packed(make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(*zip(*r)))
        for p, r in rows.items()
    }


def model(league, day):
    matches = load(ROOT / f"{league}_json.zip")
    walk = curve.Seasons(matches)
    year = int(day[:4])
    _, mean, sd, fits = next(iter(walk.years(year, year + 1)))
    out = dict(
        version="curve-v3.1",
        league=league,
        year=year,
        through=max(m["info"]["dates"][-1] for _, m in matches if m["info"]["dates"][-1] < f"{year}-01-01"),
        par=round(walk.par(day), 4),
        par_through=max(m["info"]["dates"][-1] for _, m in matches if m["info"]["dates"][-1] < day),
        mean=[[round(float(x), 4) for x in r] for r in mean],
        sd=[[round(float(x), 4) for x in r] for r in sd],
        fit=[packed(fits[k]) for k in (0, 1)],
        simple=simple(matches, year),
    )
    return out


def chases(league):
    """Past chases by completed overs: wickets, need, next-over runs, fell, met, won."""
    day = EVIDENCE_DAY[league]
    rules = profile(league, day)
    index = {n: [] for n in range(6, 20)}
    with zipfile.ZipFile(ROOT / f"{league}_json.zip") as z:
        for name in z.namelist():
            if not name.endswith(".json"):
                continue
            match = json.loads(z.read(name))
            for n, rows in index.items():
                if row := observation(rules, day, n, match):
                    w, need, _, (runs, fell, met, won) = row
                    rows.append([w, need, runs, int(fell), int(met), -1 if won is None else int(won)])
    return dict(since=rules.history_from, before=day, index=index)


def vectors(models):
    rng = random.Random(7)
    cases = []
    for league, m in models.items():
        for _ in range(400):
            innings, n = rng.randint(0, 1), rng.randint(0, 119)
            if not innings and rng.random() < 0.05:
                n = 120
            score = int(n * rng.uniform(0.6, 2.2))
            state = [innings, n, score, rng.randint(0, 9), score + rng.randint(1, 160) if innings else None]
            cases.append(dict(league=league, state=state, p=lite.first_win(m, state)))
    return cases


def write(path, var, data):
    text = json.dumps(data, separators=(",", ":"), allow_nan=False)
    path.write_text(f"var {var}={text};\n")
    print(path.relative_to(ROOT), len(text) // 1024, "KB")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--day", default=date.today().isoformat())
    a = p.parse_args()
    models = {k: model(k, a.day) for k in ("bbl", "ipl")}
    write(ROOT / "website/data/live-data.js", "LIVE", {k: dict(m, chases=chases(k)) for k, m in models.items()})
    write(ROOT / "website/test/curve-vectors.js", "CURVE_VECTORS", vectors(models))
    for k, m in models.items():
        print(k, "par", m["par"], "fitted through", m["through"], "scores through", m["par_through"])
