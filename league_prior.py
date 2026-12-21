"""Transfer only completed external bowling histories to IPL over entry."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from announced_bowler import panel, performance_rates
from captain_context import bootstrap
from cricket import load
from over_data import phase
from over_scenarios import History
from replay_clock import chronological


LEAGUES = ("bbl", "cpl", "psl", "sma")


def histories(matches, requests):
    h = History()
    # Insert read-only checkpoints into the same delayed release clock.
    queries = [(None, {"info": {"dates": [day]}}) for day in requests]
    stream = sorted(matches + queries, key=lambda item: item[1]["info"]["dates"][0])
    result = {}
    for mid, m in chronological(
        stream, lambda m: h.update(m) if "innings" in m else None
    ):
        if mid is not None:
            h.prepare(m)
            continue
        day = m["info"]["dates"][0]
        if h.through >= day:
            raise ValueError("External history crosses IPL cutoff")
        for p in requests[day]:
            result[day, p] = h.residuals["bowl", p].copy()
    return result


def design(matches, rows):
    by_id = dict(matches)
    requests = defaultdict(set)
    keys = []
    for r in rows:
        m = by_id[r.mid]
        info = m["info"]
        starter = m["innings"][0]["overs"][r.completed]["deliveries"][0]["bowler"]
        p = info["registry"]["people"][starter]
        if not p:
            raise ValueError("Missing player ID")
        day = info["dates"][0]
        requests[day].add(p)
        keys.append((day, p))
    stats = external_stats(by_id, requests, keys)
    counts = stats[:, :, :, 0].sum(axis=2)
    x = []
    for r, a in zip(rows, stats.sum(axis=1), strict=True):
        n = a[:, 0].sum()
        i = phase(r.completed)
        x.append(
            np.r_[
                np.concatenate(r.blocks[:4]),
                np.log1p(n),
                a[i, 0] / (30 + n),
                performance_rates(a, i),
            ]
        )
    return np.stack(x), counts, np.array([p for _, p in keys])


def external_stats(by_id, requests, keys):
    seen = set(by_id)
    sources = []
    for league in LEAGUES:
        external = load(f"{league}_json.zip")
        if not seen.isdisjoint(dict(external)):
            raise ValueError("Overlapping archive")
        seen.update(dict(external))
        sources.append(histories(external, requests))
    return np.array([[h[key] for h in sources] for key in keys])


def summarize(games):
    x = np.stack([np.mean(v, axis=0) for v in games.values()])
    early = np.array([y < 2026 for _, y, _ in games])
    d = x[:, 3, None] - x[:, [0, 1, 2]]
    draws = bootstrap(games).astype(float)
    lo, hi = np.quantile(draws @ d / len(x), [0.025, 0.975], axis=0)
    return dict(
        matches=len(x),
        overs=sum(map(len, games.values())),
        rmse=np.sqrt(x.mean(axis=0)).tolist(),
        change=d.mean(axis=0).tolist(),
        low=lo.tolist(),
        high=hi.tolist(),
        without2026=d[early].mean(axis=0).tolist(),
        shuffled_minus_experience=float((x[:, 4] - x[:, 2]).mean()),
    )


def run(matches):
    rows, _ = panel(matches)
    x, counts, ids = design(matches, rows)
    n = counts.sum(axis=1)
    years = np.array([r.year for r in rows])
    y = np.array([r.runs for r in rows])
    thin = np.array([r.attempts < 60 for r in rows])
    groups = defaultdict(lambda: defaultdict(list))
    for year in range(2018, 2027):
        train = years < year
        ix = np.flatnonzero((years == year) & thin)
        z = StandardScaler().fit(x[train]).transform(x)
        losses = []
        for width in (-10, -6, -4, None):
            fit = Ridge(alpha=100).fit(z[train, :width], y[train])
            pred = fit.predict(z[ix, :width])
            losses.append((pred.clip(0) - y[ix]) ** 2)
        # Exact expected error under all within-season/phase donor permutations.
        part = z[ix, -4:] @ fit.coef_[-4:]
        shuffled = losses[-1].copy()
        for band in (1, 2):
            j = np.array([phase(rows[i].completed) == band and n[i] > 0 for i in ix])
            if j.any():
                fake = (pred[j] - part[j])[:, None] + part[j]
                shuffled[j] = ((fake.clip(0) - y[ix[j], None]) ** 2).mean(axis=1)
        for i, v in zip(ix, np.column_stack([*losses, shuffled]), strict=True):
            key = "ipl", year, rows[i].mid
            groups["all"][key].append(v)
            groups["none" if not n[i] else "240+" if n[i] >= 240 else "1-239"][
                key
            ].append(v)
    scores = {k: summarize(v) for k, v in groups.items()}
    main = scores["all"]
    ref = json.loads(Path("announced-bowler.json").read_bytes())["scores"]["thin"]
    np.testing.assert_allclose(
        main["rmse"][:2], ref["match"]["rmse"][2:4], rtol=0, atol=1e-9
    )
    if (main["matches"], main["overs"]) != (220, 604):
        raise ValueError("Changed thin panel")
    test = (years >= 2018) & thin

    def coverage(mask):
        return dict(overs=int(mask.sum()), players=len(set(ids[mask])))

    return dict(
        scores=scores,
        players=coverage(test),
        covered=coverage(test & (n > 0)),
        sources={l: coverage(test & (counts[:, i] > 0)) for i, l in enumerate(LEAGUES)},
        passed=max(main["high"][1:] + main["without2026"][1:]) < 0,
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        report = run(load("ipl_json.zip"))
    Path("league-prior.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(report)
