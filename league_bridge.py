"""Can a partially pooled pre-debut league rating predict early IPL runs?"""

import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from announced_bowler import panel
from captain_context import bootstrap
from cricket import balls, load
from league_prior import LEAGUES, external_stats
from over_data import charge, phase
from over_scenarios import History
from replay_clock import chronological


@dataclass
class Entry:
    day: str
    attempts: int = 0
    residual: float = 0.0

    @property
    def year(self):
        return int(self.day[:4])


def cohort(matches):
    history = History()
    players = {}
    for _, m in chronological(matches, history.update):
        info = m["info"]
        day = info["dates"][0]
        if info["dates"][-1][:4] != day[:4]:
            raise ValueError("Unsettled debut year")
        history.prepare(m)
        norms = history.pending[id(m)]
        for _, n, b in balls(m):
            p = info["registry"]["people"][b["bowler"]]
            if not p:
                raise ValueError("Missing registry ID")
            if p not in players:
                players[p] = Entry(day)
            entry = players[p]
            if entry.day[:4] == day[:4] and entry.attempts < 60:
                entry.attempts += 1
                entry.residual += charge(b)[0] - norms[phase(n), 0]
    return players


def design(stats):
    counts = stats[:, :, :, 0]
    n = counts.sum(axis=(1, 2))[:, None]
    experience = np.column_stack(
        (np.log1p(counts.sum(axis=2)) / 5, counts.sum(axis=1) / (30 + n))
    )
    parts = 10 * stats[:, :, :, 1].sum(axis=2) / (100 + n)
    shared = np.column_stack((experience, parts.sum(axis=1)))
    # Halving the X columns quadruples the ridge cost per unit deviation.
    return experience, shared, np.column_stack((shared, parts / 2))


def bridge(entries, stats):
    years = np.array([e.year for e in entries])
    y = np.array([e.residual / e.attempts for e in entries])
    counts = stats[:, :, :, 0].sum(axis=2)
    covered = counts.sum(axis=1) > 0
    predictions = np.zeros((len(entries), 3))
    annual = {}
    matrices = design(stats)
    for year in sorted(set(years)):
        train = (years < year) & covered
        test = (years == year) & covered
        if not train.any() or not test.any():
            if year >= 2018:
                raise ValueError("Missing evaluation year")
            continue
        slopes = []
        for arm, x in enumerate(matrices):
            fit = Ridge(alpha=10).fit(x[train], y[train])
            predictions[test, arm] = fit.predict(x[test])
            if arm == 1:
                shared = 10 * fit.coef_[-1]
            if arm == 2:
                slopes = 10 * (fit.coef_[-5] + fit.coef_[-4:] / 2)
        annual[int(year)] = dict(
            train=int(train.sum()),
            test=int(test.sum()),
            source_train=(counts[train] > 0).sum(axis=0).tolist(),
            shared=float(shared),
            slopes=slopes.tolist(),
        )
    return predictions, annual


def summary(keys, errors):
    """One row per independent resampling unit, last column is H."""
    delta = errors[:, -1:] - errors[:, :-1]
    draws = bootstrap(keys).astype(float)
    lo, hi = np.quantile(draws @ delta / len(keys), [0.025, 0.975], axis=0)
    return dict(
        units=len(keys),
        rmse=np.sqrt(errors.mean(axis=0)).tolist(),
        change=delta.mean(axis=0).tolist(),
        low=lo.tolist(),
        high=hi.tolist(),
    )


def direct(players, stats, predictions):
    counts = stats[:, :, :, 0].sum(axis=2)
    selected = np.array([e.year >= 2018 for e in players.values()])
    ix = np.flatnonzero(selected & (counts.sum(axis=1) > 0))
    records = list(players.items())
    keys = [("ipl", records[i][1].year, records[i][0]) for i in ix]
    actual = np.array([e.residual / e.attempts for e in players.values()])[ix]
    errors = (predictions[ix] - actual[:, None]) ** 2
    report = summary(keys, errors)
    years = np.array([y for _, y, _ in keys])
    delta = errors[:, 2:] - errors[:, :2]
    report.update(
        total=int(selected.sum()),
        source_counts=(counts[ix] > 0).sum(axis=0).tolist(),
        short=int(sum(records[i][1].attempts < 60 for i in ix)),
        omit_year={int(y): delta[years != y].mean(axis=0).tolist() for y in set(years)},
        predictions={
            p: [*predictions[i].tolist(), float(a)]
            for i, (_, _, p), a in zip(ix, keys, actual, strict=True)
        },
    )
    report["passed"] = max(report["high"] + report["omit_year"][2026]) < 0
    return report


def clustered(rows, player=False):
    def grouped(end):
        groups = defaultdict(list)
        for year, mid, p, error in rows:
            if year < end:
                # A bowler may span seasons. Keep all their starts together.
                key = ("ipl", 0, p) if player else ("ipl", year, mid)
                groups[key].append(error)
        return groups, np.stack([np.mean(v, axis=0) for v in groups.values()])

    keys, x = grouped(2027)
    _, early = grouped(2026)
    result = summary(keys, x)
    result["without2026"] = (early[:, -1:] - early[:, :-1]).mean(axis=0).tolist()
    return result


def over_check(matches, players, issued):
    rows, _ = panel(matches)
    by_id = dict(matches)
    ids = []
    debut = []
    for r in rows:
        m = by_id[r.mid]
        ball = m["innings"][0]["overs"][r.completed]["deliveries"][0]
        p = m["info"]["registry"]["people"][ball["bowler"]]
        day = m["info"]["dates"][0]
        if players[p].day > day:
            raise ValueError("Future debut")
        ids.append(p)
        debut.append(players[p].day == day)
    thin = np.array([r.attempts < 60 for r in rows])
    years = np.array([r.year for r in rows])
    x = np.stack([np.concatenate(r.blocks[:4]) for r in rows])
    prior = np.stack([issued[p] for p in ids]) * thin[:, None]
    y = np.array([r.runs for r in rows])
    groups = defaultdict(list)
    for year in range(2018, 2027):
        train = years < year
        ix = np.flatnonzero((years == year) & thin)
        loss = []
        for raw in [x[:, :-4], x, *[np.column_stack((x, v)) for v in prior.T]]:
            z = StandardScaler().fit(raw[train]).transform(raw)
            pred = Ridge(alpha=100).fit(z[train], y[train]).predict(z[ix])
            loss.append((pred.clip(0) - y[ix]) ** 2)
        for i, err in zip(ix, np.column_stack(loss), strict=True):
            record = (year, rows[i].mid, ids[i], err)
            groups["all"].append(record)
            if debut[i]:
                groups["debut"].append(record)
            if prior[i].any():
                groups["issued"].append(record)
    result = {
        k: dict(overs=len(v), match=clustered(v), player=clustered(v, True))
        for k, v in groups.items()
    }
    main = result["all"]["match"]
    if (main["units"], result["all"]["overs"]) != (220, 604):
        raise ValueError("Changed limited-history panel")
    ref = json.loads(Path("announced-bowler.json").read_bytes())["scores"]["thin"]
    np.testing.assert_allclose(
        main["rmse"][:2], ref["match"]["rmse"][2:4], rtol=0, atol=1e-9
    )
    result["passed"] = all(
        main[k][i] < 0 for i in (0, 1, 3) for k in ("high", "without2026")
    )
    return result


def run(matches):
    players = cohort(matches)
    requests = defaultdict(set)
    keys = [(e.day, p) for p, e in players.items()]
    for day, p in keys:
        requests[day].add(p)
    stats = external_stats(dict(matches), requests, keys)
    forecasts, annual = bridge(list(players.values()), stats)
    primary = direct(players, stats, forecasts)
    downstream = over_check(
        matches, players, dict(zip(players, forecasts, strict=True))
    )
    return dict(
        leagues=LEAGUES,
        annual=annual,
        direct=primary,
        overs=downstream,
        passed=primary["passed"] and downstream["passed"],
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        report = run(load("ipl_json.zip"))
    Path("league-bridge.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(report["passed"])
