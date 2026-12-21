"""Matched first-innings continuation diagnostic, not a wicket pricing policy."""

import json
from collections import Counter, defaultdict
from copy import copy
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load, team
from first_par import ParHistory
from over_scenarios import Prefix
from replay_clock import chronological
from resource_value import transitions
from tactical_stats import lost
from verify_tactics import identified


MODELS = ("resource", "A", "P", "B", "C", "D")
CONTRASTS = ((1, 0), (2, 1), (3, 2), (4, 3), (5, 4), (5, 1))


@dataclass
class Snapshot:
    mid: str
    year: int
    over: int
    score: int
    lost: int
    pair: tuple
    resource: float
    blocks: tuple
    outcome: int | None


def bowling(h, s, field):
    # Marginal capacity only: no assumption about who actually bowls later.
    left = 20 - s.n
    capacity = []
    quality = []
    for p in sorted(field):
        cap = min(4 - s.used[p], (left + int(p not in s.last)) // 2)
        if cap <= 0:
            continue
        stats = h.residuals["bowl", p]
        n = stats[:, 0].sum()
        role = n / (n + 100)
        death = stats[2, 0] / (n + 100)
        capacity.append([cap, cap * role, cap * death, cap * int(s.used[p] > 0)])
        quality.append(h.rates(h.bowl[p]))
    if not capacity:
        raise ValueError("Empty bowling pool")
    counts = np.asarray(capacity)
    weights = counts[:, 1] + 0.1 * counts[:, 0]
    return np.r_[
        counts.sum(axis=0),
        np.average(quality, axis=0, weights=weights),
        len(s.used),
        sum(v == 4 for v in s.used.values()),
    ]


def batting(h, s, waiting, slot):
    """Integrate only over the next vacancy, not the eventual scorecard order."""
    pool = sorted(waiting)
    if len(s.pair) == 2:
        choices = [None]
    elif len(s.pair) == 1 and pool:
        choices = pool
    else:
        raise ValueError("Unknown batting resources")
    features = []
    weights = []
    for new in choices:
        pair = list(s.pair) + ([new] if new else [])
        rest = [p for p in pool if p != new]
        faced = sorted(np.log1p(s.faced[p]) for p in pair)
        x, y = [h.rates(h.bat[p]) for p in pair]
        depth = np.zeros(6)
        if rest:
            pos = slot + int(new is not None)
            next_weights = [1 + h.entries[p, pos] for p in rest]
            rates = np.stack([h.rates(h.bat[p]) for p in rest])
            top = np.array(
                [
                    (sum(h.entries[p, i] for i in range(1, 8)) + 3.5)
                    / (sum(h.entries[p, i] for i in range(1, 12)) + 6)
                    for p in rest
                ]
            )
            depth = np.r_[
                len(rest),
                top.sum(),
                np.average(rates, axis=0, weights=next_weights),
                top @ rates,
            ]
        features.append(np.r_[faced, x + y, abs(x - y), depth])
        weights.append(1 + h.entries[new, slot] if new else 1)
    avg = np.average(features, axis=0, weights=weights)
    return avg[:2], avg[2:6], avg[6:]


def snapshot(mid, h, s, waiting, slot, field, outcome, bowling_features=bowling):
    par, venue, era = h.env
    resource = h.table[6 * (20 - s.n), s.w] * par / h.table[120, 0]
    base = [
        s.n,
        s.score / s.n,
        s.w,
        s.w**2,
        resource,
        par,
        venue,
        era,
        s.last_runs,
        s.last_falls,
        len(s.pair) == 1,
        *(s.n == k for k in range(6, 16)),
    ]
    blocks = (base, *batting(h, s, waiting, slot), bowling_features(h, s, field))
    return Snapshot(
        mid, h.year, s.n, s.score, s.w, tuple(s.pair), resource, blocks, outcome
    )


def active_prefixes(m, xi, skips, through=15):
    """Mutable prefix and active pools, consumed before advancing the iterator."""
    ids = m["info"]["registry"]["people"]
    inn = m["innings"][0]
    batting_team = team(inn["team"])
    active = {t: set(players) for t, players in xi.items()}
    field = next(xi for t, xi in active.items() if t != batting_team)
    seen = set()
    s = Prefix(None)
    for o in inn["overs"][:through]:
        if o["over"] != s.n:
            skips["numbering"] += 1
            break
        balls = []
        for b in o["deliveries"]:
            for sub in b.get("replacements", {}).get("match", []):
                xi = active[team(sub["team"])]
                if ids[sub["out"]] not in xi:
                    skips["substitution"] += 1
                    return
                xi.remove(ids[sub["out"]])
                xi.add(ids[sub["in"]])
            ball = identified(b, ids)
            pair = {ball["batter"], ball["non_striker"]}
            if not pair <= active[batting_team] or ball["bowler"] not in field:
                skips["unconfirmed player"] += 1
                return
            seen.update(pair)
            balls.append(ball)
        try:
            s.observe(balls)
        except ValueError:
            skips["invalid completed over"] += 1
            break
        if s.w >= 10:
            break
        if s.n < 6:
            continue
        waiting = active[batting_team] - seen
        if len(s.pair) != 2 and (
            len(s.pair) != 1 or not waiting or not lost(balls[-1])
        ):
            skips["ambiguous vacancy"] += 1
            break

        yield s, waiting, len(seen) + 1, field


def checkpoints(mid, m, h, total, skips, bowling_features=bowling):
    for s, waiting, slot, field in active_prefixes(m, h.xi, skips):

        def make(state):
            return snapshot(
                mid,
                h,
                state,
                waiting,
                slot,
                field,
                total - s.score,
                bowling_features,
            )

        row = make(s)
        scenarios = {}
        if mid == "1136620" and s.n == 9:
            # Fixed clock and score, same waiting pool and opposition.
            for gone in s.pair:
                alt = copy(s)
                alt.pair = [p for p in s.pair if p != gone]
                alt.w += 1
                alt.last_falls += 1
                scenarios[gone] = make(alt)
                scenarios[gone].outcome = None
        yield row, scenarios


def collect(matches, bowling_features=bowling):
    h = ParHistory(matches)
    skips = Counter()
    rows = []
    example = {}
    for mid, m in chronological(matches, h.update):
        h.prepare(m)
        if m["info"]["dates"][-1][:4] != str(h.year):
            raise ValueError("Cross-year match")
        events = transitions(m)
        if not events or m["innings"][0].get("penalty_runs"):
            continue
        for row, alts in checkpoints(
            mid, m, h, sum(e[-1] for e in events), skips, bowling_features
        ):
            rows.append(row)
            if alts:
                names = {v: k for k, v in m["info"]["registry"]["people"].items()}
                example = {
                    "observed_pair": row,
                    **{names[k]: v for k, v in alts.items()},
                }
    return rows, example, skips


def matrix(rows, width):
    return np.stack([np.concatenate(r.blocks[:width]) for r in rows])


def predict(train, test):
    y = np.array([r.outcome - r.resource for r in train])
    baseline = np.array([r.resource for r in test])
    predictions = [baseline]
    for width in range(1, len(MODELS)):
        fit = make_pipeline(StandardScaler(), Ridge(alpha=100)).fit(
            matrix(train, width), y
        )
        predictions.append(np.maximum(0, baseline + fit.predict(matrix(test, width))))
    return np.stack(predictions, axis=1)


def fit_sensitivity(train, example):
    """Exploratory coefficient uncertainty only; all player histories stay fixed."""
    keys, index = np.unique([r.mid for r in train], return_inverse=True)
    rng = np.random.default_rng(42)
    x = matrix(train, 5)
    y = np.array([r.outcome - r.resource for r in train])
    query = [example[k] for k in ("observed_pair", "Shakib Al Hasan", "KS Williamson")]
    z = matrix(query, 5)
    base = np.array([r.resource for r in query])
    draws = []
    for _ in range(1000):
        weights = rng.multinomial(len(keys), np.full(len(keys), 1 / len(keys)))[index]
        scale = StandardScaler().fit(x, sample_weight=weights)
        fit = Ridge(alpha=100).fit(scale.transform(x), y, sample_weight=weights)
        pair, shakib, williamson = np.maximum(0, base + fit.predict(scale.transform(z)))
        draws.append([pair - shakib, pair - williamson, shakib - williamson])
    return dict(
        zip(
            ("Shakib Al Hasan", "KS Williamson", "extra_loss_Williamson"),
            np.quantile(draws, [0.025, 0.975], axis=0).T.tolist(),
            strict=True,
        )
    )


def summarize(records):
    games = defaultdict(list)
    for r, p in records:
        games["ipl", r.year, r.mid].append((p - r.outcome) ** 2)
    means = np.array([np.mean(v, axis=0) for v in games.values()])
    delta = np.column_stack([means[:, a] - means[:, b] for a, b in CONTRASTS])
    earlier = np.array([year < 2026 for _, year, _ in games])
    lo, hi = np.quantile(bootstrap(games) @ delta / len(games), [0.025, 0.975], axis=0)
    return dict(
        matches=len(games),
        checkpoints=len(records),
        rmse=dict(zip(MODELS, np.sqrt(means.mean(axis=0)).tolist(), strict=True)),
        changes={
            f"{MODELS[a]}-{MODELS[b]}": dict(
                mse=delta[:, i].mean(),
                low=lo[i],
                high=hi[i],
                without2026=delta[earlier, i].mean(),
            )
            for i, (a, b) in enumerate(CONTRASTS)
        },
    )


def run(matches):
    rows, example, skips = collect(matches)
    records = []
    scenarios = {}
    sensitivity = {}
    for year in range(2018, 2027):
        train = [r for r in rows if r.year < year]
        test = [r for r in rows if r.year == year]
        records.extend(zip(test, predict(train, test), strict=True))
        if year == 2018 and example:
            sensitivity = fit_sensitivity(train, example)
            scenarios = {
                name: dict(zip(MODELS, p.tolist(), strict=True))
                for name, p in zip(
                    example, predict(train, list(example.values())), strict=True
                )
            }
    overall = summarize(records)
    primary = overall["changes"]["C-B"]
    return dict(
        overall=overall,
        passed=bool(primary["high"] < 0 and primary["without2026"] < 0),
        vacancy=summarize([(r, p) for r, p in records if len(r.pair) == 1]),
        by_over={
            n: summarize([(r, p) for r, p in records if r.over == n])
            for n in range(6, 16)
        },
        final=scenarios,
        fit95=sensitivity,
        stopped_prefixes=dict(skips),
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        result = run(load("ipl_json.zip"))
    Path("remaining-depth.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    print(result["overall"])
