"""Conditional next-attempt forecasts on observed repeat-wicket risk sets."""

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from delivery_study import fitted
from distribution_study import DistributionHistory
from over_data import phase
from over_dependence import prefixes
from over_kernel import event, kernel
from over_scenarios import Prefix
from replay_clock import chronological
from tactical_stats import lost
from two_over_panel import windows
from verify_tactics import identified


ARMS = "ABCDE"
WIDTHS = (0, 4, 7, 13, 29)
TIMING = ("1", "2-3", "4-6", "7-12")


@dataclass
class Clock:
    legal: int = 12
    attempts: int = 0
    survivor: str | None = None
    over: int = -1

    def before(self, striker, faced, n, wickets, pace):
        if self.legal >= 12:
            return np.zeros(WIDTHS[-1]), ()
        band = int(self.legal >= 1) + int(self.legal >= 3) + int(self.legal >= 6)
        time = np.eye(4)[band]
        survivor = striker == self.survivor
        exposure = np.log1p(faced)
        chase = pace is not None
        fast = chase and pace >= 12
        features = np.r_[
            time,
            not survivor,
            not survivor and faced == 0,
            exposure * (not survivor),
            survivor,
            exposure * survivor,
            time * survivor,
            time * chase,
            time * fast,
            time * (wickets >= 4),
            time * (n >= 15),
        ]
        groups = [
            TIMING[band],
            "survivor" if survivor else "incoming",
            "chase" if chase else "first",
            "same" if self.over == n else "next",
        ]
        if chase:
            groups.append("high" if fast else "medium" if pace >= 8 else "low")
        if not self.attempts:
            groups.append("immediate")
        return features, tuple(groups)

    def observe(self, b, e, n):
        if e[5]:
            self.legal = self.attempts = 0
            self.survivor = b["non_striker" if e[5] == 1 else "batter"]
            self.over = n
        else:
            self.legal += int(not e[3])
            self.attempts += 1


def risk_sets(matches):
    """Build evaluation labels separately. No risk-set membership enters a fit."""
    risk = Counter()
    count = hits = empty = repeats = 0
    games = dict(matches)
    for w, y, _ in windows(matches, Counter()):
        count += 1
        if not y.wickets:
            continue
        hits += 1
        mid, i, n = w.key
        seen = opportunities = 0
        runs = legal = 0
        for o in games[mid]["innings"][i - 1]["overs"][n : n + 2]:
            for j, b in enumerate(o["deliveries"]):
                if seen == 1:
                    risk[mid, i, o["over"], j] += 1
                    opportunities += 1
                e = event(b)
                runs += e[1]
                legal += int(not e[3])
                seen += int(bool(e[5]))
                if (
                    seen >= 2
                    or seen >= w.left
                    or legal >= 12
                    or (w.need and runs >= w.need)
                ):
                    break
            else:
                continue
            break
        if seen != min(2, y.wickets):
            raise ValueError(w.key)
        empty += int(not opportunities)
        repeats += int(seen == 2)
    return risk, dict(
        windows=count, first_hits=hits, no_next_attempt=empty, repeats=repeats
    )


@dataclass
class Row:
    year: int
    mid: str
    x: np.ndarray
    outcome: tuple
    free: int
    train: bool
    weight: int
    groups: tuple
    announced: bool = True
    vacancy: bool = False
    starter: bool = True
    entrant: np.ndarray | None = None
    opening_slot: bool = False


def innings_rows(mid, m, i, inn, h, risk, score_all=False, profiles=False):
    ids = m["info"]["registry"]["people"]
    year = int(m["info"]["dates"][0][:4])
    s = Prefix(inn.get("target", {}).get("runs"))
    faced = Counter()
    clock = Clock()
    for n, o in enumerate(inn["overs"][:20]):
        if o["over"] != n or not o["deliveries"]:
            break
        balls = [identified(b, ids) for b in o["deliveries"]]
        starter = balls[0]["bowler"]
        vacancy = (
            n > 0
            and len(s.pair) == 1
            and bool(lost(inn["overs"][n - 1]["deliveries"][-1]))
        )
        opening_pair = (balls[0]["batter"], balls[0]["non_striker"])
        events = [(None, event(b)) for b in balls]
        need = 0 if s.target is None else s.target - s.score
        for j, (b, (_, e), path) in enumerate(
            zip(balls, events, prefixes(events, need, n), strict=True)
        ):
            key = mid, i, n, j
            striker = b["batter"]
            train = n >= 6 and len(s.pair) == 2
            exposed = score_all and n >= 6
            if train or risk[key] or exposed:
                pace = path[4] if s.target is not None else None
                extra, groups = clock.before(
                    striker, faced[striker], n, s.w + path[2], pace
                )
                if risk[key] and not groups:
                    raise ValueError(("Missing wicket context", key))
                # The original model freezes starter and pair profiles for the
                # over. At a split, score the actual announced relief bowler.
                for p in dict.fromkeys((starter, b["bowler"])):
                    if p != starter and not (risk[key] or exposed):
                        continue
                    actors = h.features(s, p)[0]
                    actor = s.pair.index(striker) if striker in s.pair else -1
                    x = np.r_[actors[actor], path[:6], extra]
                    yield Row(
                        year,
                        mid,
                        x,
                        e,
                        path[5],
                        train and p == starter,
                        risk[key] if p == b["bowler"] else 0,
                        groups,
                        p == b["bowler"],
                        vacancy,
                        p == starter,
                        h.vector(0, striker, phase(n))
                        if profiles and actor == -1
                        else None,
                        vacancy and actor == -1 and striker in opening_pair,
                    )
            clock.observe(b, e, n)
            faced[striker] += int(e[3] != 1)
        try:
            s.observe(balls)
        except ValueError:
            break


def collect(matches, risk, score_all=False, profiles=False):
    h = DistributionHistory()
    for mid, m in chronological(matches, h.update):
        h.prepare(m)
        info = m["info"]
        if info["dates"][0][:4] != info["dates"][-1][:4]:
            raise ValueError("Cross-year match")
        if (
            info["overs"] != 20
            or info["balls_per_over"] != 6
            or info["outcome"].get("method")
            or len(m["innings"]) < 2
            or m["innings"][1].get("target", {}).get("overs") != 20
        ):
            continue
        for i, inn in enumerate(m["innings"][:2], 1):
            if not inn.get("super_over") and not inn.get("penalty_runs"):
                yield from innings_rows(mid, m, i, inn, h, risk, score_all, profiles)


def probabilities(p, free, events, weights):
    # Within-class mass, dismissal mass and first moment on each legal support.
    moments = np.zeros((2, 7, 3))
    for e, weight in zip(events, weights, strict=True):
        moments[: 1 + e[6], e[0]] += weight * np.array([1, e[5] != 0, e[1]])
    valid = moments[free]
    joint = p[:, :, None] * valid
    joint /= joint[:, :, 0].sum(axis=1)[:, None, None]
    return joint[:, :, 0], joint[:, :, 1].sum(axis=1), joint[:, :, 2].sum(axis=1)


def fold(train, test):
    events, weights = kernel(Counter(r.outcome for r in train))
    x = np.stack([r.x for r in train])
    y = np.array([r.outcome[0] for r in train])
    z = np.stack([r.x for r in test])
    free = np.array([r.free for r in test], int)
    actual = np.array([r.outcome for r in test])
    wicket = actual[:, 5] != 0
    results = []
    for width in WIDTHS:
        k = x.shape[1] - WIDTHS[-1] + width
        scale, model = fitted(x[:, :k], slice(None), y)
        p = model.predict_proba(scale.transform(z[:, :k]))
        classes, q, mean = probabilities(p, free, events, weights)
        ll = -np.log(classes[np.arange(len(test)), actual[:, 0]].clip(1e-12))
        binary = -np.log(np.where(wicket, q, 1 - q).clip(1e-12))
        results.append(np.column_stack((binary, ll, q, mean, wicket, actual[:, 1])))
    return np.stack(results, axis=1)


def summarize(games):
    counts = np.array([g[0] for g in games.values()])
    totals = np.stack([g[1] for g in games.values()])
    losses = totals[:, :, :2] / counts[:, None, None]
    delta = losses[:, [4, 1, 2, 3, 4]] - losses[:, [0, 0, 1, 2, 3]]
    weights = bootstrap(games).astype(float)
    draws = weights @ delta.reshape(len(counts), -1) / len(counts)
    lo, hi = np.quantile(draws, [0.025, 0.975], axis=0).reshape(2, 5, 2)
    gap = totals[:, :, 2:4] - totals[:, :, 4:]
    gaps = (weights @ gap.reshape(len(counts), -1)) / (weights @ counts)[:, None]
    return dict(
        matches=len(counts),
        attempts=int(counts.sum()),
        losses=losses.mean(axis=0).tolist(),
        delta=delta.mean(axis=0).tolist(),
        low=lo.tolist(),
        high=hi.tolist(),
        rates=(totals[:, :, 2:].sum(axis=0) / counts.sum()).tolist(),
        gap95=np.quantile(gaps, [0.025, 0.975], axis=0).reshape(2, 5, 2).tolist(),
        passed=bool((hi[0] < 0).all()),
    )


def run(matches):
    risk, audit = risk_sets(matches)
    rows = list(collect(matches, risk))
    groups = defaultdict(dict)
    for year in range(2018, 2027):
        train = [r for r in rows if r.year < year and r.train]
        test = [r for r in rows if r.year == year and r.weight]
        for r, v in zip(test, fold(train, test), strict=True):
            for group in ("all", *r.groups):
                key = "ipl", year, r.mid
                n, total = groups[group].get(key, (0, 0))
                groups[group][key] = n + r.weight, total + r.weight * v
        print(year, len(train), len(test), flush=True)
    result = {k: summarize(g) for k, g in groups.items()}
    audit["unique_attempts"] = len(risk)
    if (
        audit["windows"] != 11000
        or result["all"]["attempts"] != sum(risk.values())
        or round(result["all"]["rates"][0][2] * sum(risk.values())) != audit["repeats"]
    ):
        raise ValueError("Risk-set mismatch")
    return dict(audit=audit, **result)


if __name__ == "__main__":
    with threadpool_limits(1):
        report = run(load("ipl_json.zip"))
    Path("post-wicket.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(report["all"])
