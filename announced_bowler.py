"""Incremental value of pre-day starter performance given deployment role."""

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from distribution_study import run_crps
from first_par import ParHistory
from over_data import phase
from over_scenarios import band_rates
from remaining_depth import active_prefixes
from replay_clock import chronological
from resource_value import transitions
from tactical_stats import lost


@dataclass
class Over:
    mid: str
    year: int
    completed: int
    attempts: int
    blocks: tuple
    runs: int
    wicket: bool


def performance_rates(stats, band):
    return np.r_[
        stats[:, 1:].sum(axis=0) / (100 + stats[:, 0].sum()), band_rates(stats, band)
    ]


def features(h, s, starter, exact, rest):
    band = phase(s.n)
    vacancy = len(s.pair) == 1
    base = np.r_[
        np.eye(14)[s.n - 6],
        s.score / s.n,
        s.w,
        s.w**2,
        s.last_runs,
        s.last_falls,
        vacancy,
        h.env,
    ]
    pair = list(s.pair) + ([None] if vacancy else [])
    faced = sorted(s.faced[b] if b is not None else 0 for b in pair)
    a, b = [
        band_rates(h.residuals["bat", p], band) if p is not None else np.zeros(2)
        for p in pair
    ]
    batting = np.r_[np.log1p(faced), a + b, abs(a - b)]
    stats = h.residuals["bowl", starter]
    total = stats[:, 0].sum()
    count = stats[band, 0]
    role = np.r_[
        np.log1p([total, count, exact]),
        count / (30 + total),
        total / (100 + total),
        count / (100 + count),
        s.used[starter],
        rest,
    ]
    local = band_rates(stats, band)
    performance = performance_rates(stats, band)
    interactions = np.r_[local * (band == 2), local * (faced[0] == 0)]
    return base, batting, role, performance, interactions


def panel(matches):
    h = ParHistory(matches)
    exact = Counter()
    skips = Counter()
    audit = Counter()
    rows = []
    keys = set()

    def release(m):
        h.update(m)
        ids = m["info"]["registry"]["people"]
        for inn in m["innings"][:2]:
            for o in inn["overs"]:
                exact.update((ids[b["bowler"]], o["over"]) for b in o["deliveries"])

    for mid, m in chronological(matches, release):
        h.prepare(m)
        info = m["info"]
        if int(info["dates"][-1][:4]) != h.year:
            raise ValueError("Cross-year training match")
        inn = m["innings"][0]
        if not transitions(m) or inn.get("penalty_runs"):
            continue
        ids = info["registry"]["people"]
        overs = inn["overs"]
        for s, _, _, field in active_prefixes(m, h.xi, skips, 19):
            if s.n >= len(overs):
                break
            key = mid, s.n
            if key in keys or overs[s.n]["over"] != s.n:
                raise ValueError(key)
            keys.add(key)
            balls = overs[s.n]["deliveries"]
            starter = ids[balls[0]["bowler"]]
            rest = next(
                (
                    i
                    for i, o in enumerate(reversed(overs[: s.n]))
                    if any(ids[b["bowler"]] == starter for b in o["deliveries"])
                ),
                0,
            )
            x = features(h, s, starter, exact[starter, s.n], rest)
            # Outcomes, split and duration are labels/audits only.
            rows.append(
                Over(
                    mid,
                    h.year,
                    s.n,
                    int(h.bowl[starter][0]),
                    x,
                    sum(b["runs"]["total"] for b in balls),
                    any(lost(b) for b in balls),
                )
            )
            if h.year >= 2018:
                legal = sum(
                    not {"wides", "noballs"}.intersection(b.get("extras", {}))
                    for b in balls
                )
                audit.update(
                    partial=int(legal < 6),
                    extra_legal=int(legal > 6),
                    split=int(any(ids[b["bowler"]] != starter for b in balls)),
                    vacancy=int(len(s.pair) == 1),
                    outside=int(starter not in field),
                )
    return rows, dict(audit=audit, prefix_stops=skips)


def distribution_scores(prob, classes, actual):
    pmf = np.zeros((len(actual), int(max(classes)) + 1))
    pmf[:, classes] = prob
    np.testing.assert_allclose(pmf.sum(axis=1), 1, rtol=0, atol=1e-12)
    crps = [run_crps(p, y) for p, y in zip(pmf, actual, strict=True)]
    tails = [(pmf[:, k:].sum(axis=1) - (actual >= k)) ** 2 for k in (10, 15)]
    return np.column_stack([crps, *tails])


def shuffled_loss(test, baseline, contribution, actual):
    """Post-hoc only. Average held-out squared error over all permutations."""
    groups = defaultdict(list)
    for i, r in enumerate(test):
        groups[r.mid, phase(r.completed)].append(i)
    errors = np.empty(len(test))
    for ix in groups.values():
        # Each recipient sees every donor equally often under a permutation.
        predicted = (baseline[ix, None] + contribution[ix]).clip(0)
        errors[ix] = ((predicted - actual[ix, None]) ** 2).mean(axis=1)
    return errors


def evaluate(train, test):
    y = np.array([r.runs for r in train])
    out = np.array([r.wicket for r in train])
    actual = np.array([r.runs for r in test])
    wicket = np.array([r.wicket for r in test])
    raw = np.stack([np.concatenate(r.blocks) for r in train + test])
    scale = StandardScaler().fit(raw[: len(train)])
    x = scale.transform(raw)
    scores = []
    widths = np.cumsum(list(map(len, train[0].blocks)))
    for arm, width in enumerate(widths):
        z, query = x[: len(train), :width], x[len(train) :, :width]
        model_mean = Ridge(alpha=100).fit(z, y)
        raw_mean = model_mean.predict(query)
        mean = raw_mean.clip(0)
        if arm == 3:
            contribution = query[:, widths[2] :] @ model_mean.coef_[widths[2] :]
            shuffled = shuffled_loss(
                test, raw_mean - contribution, contribution, actual
            )
        risk = (
            LogisticRegression(C=0.01, max_iter=500)
            .fit(z, out)
            .predict_proba(query)[:, 1]
        )
        model = LogisticRegression(C=0.01, max_iter=500).fit(z, y)
        distribution = distribution_scores(
            model.predict_proba(query), model.classes_, actual
        )
        scores.append(
            np.column_stack(((mean - actual) ** 2, (risk - wicket) ** 2, distribution))
        )
    return np.stack(scores, axis=1), shuffled


def summarize(games):
    sizes = np.array([len(v) for v in games.values()])
    x = np.stack([np.mean(v, axis=0) for v in games.values()])
    early = np.array([year < 2026 for _, year, _ in games])
    delta = np.diff(x, axis=1)
    draws = bootstrap(games).astype(float)
    result = dict(matches=len(games), overs=int(sizes.sum()))
    for name, w in (("match", np.ones_like(sizes)), ("over", sizes)):
        sample = (draws @ (delta.reshape(len(x), -1) * w[:, None])) / (draws @ w)[
            :, None
        ]
        lo, hi = np.quantile(sample, [0.025, 0.975], axis=0).reshape(2, 4, 5)
        metrics = np.average(x, weights=w, axis=0)
        result[name] = dict(
            rmse=np.sqrt(metrics[:, 0]).tolist(),
            metrics=metrics.tolist(),
            change=np.average(delta, weights=w, axis=0).tolist(),
            low=lo.tolist(),
            high=hi.tolist(),
            without2026=np.average(delta[early], weights=w[early], axis=0).tolist(),
        )
    return result


def run(matches):
    rows, report = panel(matches)
    groups = defaultdict(lambda: defaultdict(list))
    diagnostic = defaultdict(list)
    for year in range(2018, 2027):
        train = [r for r in rows if r.year < year]
        test = [r for r in rows if r.year == year]
        print(year, len(train), len(test), flush=True)
        scores, shuffled = evaluate(train, test)
        for r, score, negative in zip(test, scores, shuffled, strict=True):
            key = "ipl", year, r.mid
            diagnostic[key].append(negative - score[2, 0])
            for name in (
                "all",
                "death" if r.completed >= 15 else "middle",
                "supported" if r.attempts >= 60 else "thin",
            ):
                groups[name][key].append(score)
    report["scores"] = {k: summarize(v) for k, v in groups.items()}
    report["shuffled_minus_role_mse"] = float(
        np.mean([np.mean(g) for g in diagnostic.values()])
    )
    primary = report["scores"]["all"]["match"]
    report["passed"] = max(primary["high"][2][0], primary["without2026"][2][0]) < 0
    return report


if __name__ == "__main__":
    with threadpool_limits(1):
        report = run(load("ipl_json.zip"))
    Path("announced-bowler.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n"
    )
    print(report["passed"], report["scores"]["all"]["match"]["rmse"])
