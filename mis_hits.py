"""Do mis-hits predict runs still to come? See docs/research/mis-hits.md."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from companion import curve
from cricket import load
from shot_labels import load_labels

POINTS = (36, 60, 90)


def legal(ball):
    return not {"wides", "noballs"}.intersection(ball.get("extras", {}))


def innings_rows(mid, inn, number, labels, field):
    """State, mis-hit counts and later runs at each checkpoint of one innings."""
    balls = [(o["over"] + 1, n, b) for o in inn["overs"] for n, b in enumerate(o["deliveries"], 1)]
    runs = [b["runs"]["total"] for _, _, b in balls]
    count = score = lost = tagged = bad = 0
    out = []
    for i, (over, n, b) in enumerate(balls):
        score += runs[i]
        falls = sum(w["kind"] not in ("retired hurt", "retired not out") for w in b.get("wickets", []))
        lost += falls
        tag = labels.get((mid, number, over, n), {}).get(field)
        if tag in ("0", "1") and not falls:
            tagged += 1
            bad += tag == "0"
        if not legal(b):
            continue
        count += 1
        if count in POINTS and lost < 10 and i + 1 < len(balls):
            later = balls[i + 1 :]
            k = next((j for j, c in enumerate(np.cumsum([legal(x[2]) for x in later]), 1) if c == 30), len(later))
            out.append(
                dict(n=count, score=score, lost=lost, tagged=tagged, bad=bad, rest=sum(runs[i + 1 :]), next30=sum(runs[i + 1 : i + 1 + k]))
            )
    return out, tagged, bad


def build(field, start):
    matches = load("ipl_json.zip")
    labels = load_labels(matches)
    walk = curve.Seasons(matches)
    tables = {y: (mean, sd, fits) for y, mean, sd, fits in walk.years(2018, 2025)}
    rows, waiting = [], []
    rate = {"n": 0, "bad": 0, "year": None, "prior": 0.28}
    for mid, m in matches:
        day, year = m["info"]["dates"][0], int(m["info"]["dates"][0][:4])
        if not start <= year <= 2024:
            continue
        for end, t, b in [w for w in waiting if w[0] < day]:
            rate["n"] += t
            rate["bad"] += b
        waiting = [w for w in waiting if w[0] >= day]
        if year != rate["year"]:
            if rate["n"]:
                rate["prior"] = rate["bad"] / rate["n"]
            rate.update(n=0, bad=0, year=year)
        r = (rate["bad"] + 2000 * rate["prior"]) / (rate["n"] + 2000)
        inns = [x for x in m["innings"] if not x.get("super_over")][:2]
        full = len(inns) == 2 and not m["info"]["outcome"].get("method") and inns[1].get("target", {}).get("overs") == 20
        mean, sd, fits = tables[year]
        par = walk.par(day)
        for number, inn in enumerate(inns, 1):
            got, t, b = innings_rows(mid, inn, number, labels, field)
            waiting.append((m["info"]["dates"][-1], t, b))
            if not full:
                continue
            for g in got:
                if g["tagged"] < 0.8 * g["n"] - g["lost"]:
                    continue
                target = inns[1]["target"]["runs"] if number == 2 else None
                left = 120 - g["n"]
                rows.append(
                    dict(
                        g, id=mid, day=day, year=year, innings=number, left=left, target=target, y=curve.label(m),
                        base=par / mean[120][0] * mean[left][g["lost"]], pace=g["score"] - par * g["n"] / 120,
                        miss=(g["bad"] + 30 * r) / (g["tagged"] + 30) - r,
                        p=curve.predict(fits, (number - 1, g["n"], g["score"], g["lost"], target), par, mean, sd),
                    )
                )
    return rows


def similar(rows):
    """Give each state the mis-hit rate of its closest earlier look-alike."""
    past = defaultdict(list)
    for r in sorted(rows, key=lambda r: (r["day"], r["id"])):
        pool = [q for q in past[r["innings"], r["n"]] if q["day"] < r["day"]][-100:]
        r["other"] = min(pool, key=lambda q: abs(q["score"] - r["score"]) + 6 * abs(q["lost"] - r["lost"]))["miss"] if pool else 0.0
        past[r["innings"], r["n"]].append(r)


def walk_forward(rows, outcome, extra):
    """Squared error by row, training on earlier seasons, one fit per innings and checkpoint."""
    error = {}
    coef = defaultdict(list)
    for year in range(2020, 2025):
        for key in {(r["innings"], r["n"]) for r in rows}:
            train = [r for r in rows if r["year"] < year and (r["innings"], r["n"]) == key]
            test = [r for r in rows if r["year"] == year and (r["innings"], r["n"]) == key]
            if not test:
                continue

            def x(part):
                cols = [np.ones(len(part)), [r["base"] for r in part], [r["pace"] for r in part], [r["lost"] for r in part]]
                if key[0] == 2:
                    cols.append([(r["target"] - r["score"]) / r["left"] for r in part])
                if extra:
                    cols.append([r[extra] * r["left"] for r in part])
                return np.column_stack(cols)

            b = np.linalg.lstsq(x(train), np.array([outcome(r) for r in train], float), rcond=None)[0]
            if extra:
                coef[key].append(round(float(b[-1]), 2))
            for r, f in zip(test, x(test) @ b):
                error[r["id"], r["innings"], r["n"]] = (outcome(r) - f) ** 2
    return error, dict(coef)


def compare(rows, a, b):
    year = {r["id"]: r["year"] for r in rows}
    groups = defaultdict(list)
    for r in rows:
        k = r["id"], r["innings"], r["n"]
        if k in a:
            groups[r["id"]].append(b[k] - a[k])
    years = defaultdict(list)
    for mid, v in groups.items():
        years[year[mid]].append(np.mean(v))
    rng, n = np.random.default_rng(42), len(groups)
    draws = sum(rng.choice(v, (10000, len(v))).sum(axis=1) for v in years.values()) / n
    lo, hi = np.quantile(draws, [0.025, 0.975])
    return dict(matches=n, delta=float(sum(map(sum, years.values())) / n), ci95=[float(lo), float(hi)], by_year={y: round(float(np.mean(v)), 2) for y, v in sorted(years.items())})


def rmse(e):
    by = defaultdict(list)
    for k, v in e.items():
        by[k[0]].append(v)
    return float(np.sqrt(np.mean([np.mean(v) for v in by.values()])))


def runs_test(rows, outcome):
    a, _ = walk_forward(rows, outcome, None)
    b, coef = walk_forward(rows, outcome, "miss")
    p, _ = walk_forward(rows, outcome, "other")
    return dict(rmse=dict(A=rmse(a), B=rmse(b), P=rmse(p)), B_minus_A=compare(rows, a, b), B_minus_P=compare(rows, p, b), coef={str(k): v for k, v in coef.items()})


def winner_test(rows):
    """Add the mis-hit rate to v3's log-odds: one shared slope, earlier seasons only."""
    rows = [r for r in rows if r["y"] is not None]
    off = np.array([np.log(r["p"] / (1 - r["p"])) for r in rows])
    x = np.array([(-1 if r["innings"] == 1 else 1) * r["miss"] * np.sqrt(r["left"]) for r in rows])
    y, year = np.array([r["y"] for r in rows], float), np.array([r["year"] for r in rows])
    a, b, slopes = {}, {}, []
    for t in range(2020, 2025):
        tr, w = year < t, 0.0
        for _ in range(50):
            q = 1 / (1 + np.exp(-off[tr] - w * x[tr]))
            w -= (x[tr] @ (q - y[tr]) + 0.1 * w) / (x[tr] ** 2 @ (q * (1 - q)) + 0.1)
        slopes.append(round(float(w), 2))
        for i in np.where(year == t)[0]:
            k = rows[i]["id"], rows[i]["innings"], rows[i]["n"]
            s = 1 if y[i] else -1
            a[k], b[k] = np.log1p(np.exp(-s * off[i])), np.log1p(np.exp(-s * (off[i] + w * x[i])))
    return dict(compare(rows, a, b), slopes=slopes)


if __name__ == "__main__":
    report = {}
    for name, field, start in (("workbook", "control", 2018), ("second source", "ctrl", 2019)):
        rows = build(field, start)
        similar(rows)
        first = [r for r in rows if r["innings"] == 1]
        out = dict(states=len(rows), miss_sd=float(np.std([r["miss"] for r in rows])), primary=runs_test(first, lambda r: r["rest"]))
        if name == "workbook":
            early = [r for r in rows if r["n"] < 90]
            out["next30"] = runs_test(early, lambda r: r["next30"])
            out["winner"] = winner_test(rows)
            out["planted"] = runs_test(first, lambda r: r["rest"] - 100 * r["miss"] * r["left"] / 84)
        report[name] = out
    Path("mis-hits.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))
