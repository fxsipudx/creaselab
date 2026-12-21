"""IPL first-innings environment, live surplus and replacement ablations."""

import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

import numpy as np
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import fixture, load, team
from delivery_study import fitted
from distribution_study import DistributionHistory
from over_data import phase
from over_dependence import TAILS, attempts, scores
from over_kernel import kernel, propagate
from over_scenarios import panel
from resource_level import levels
from resource_value import Resource, transitions
from venue import PRIOR_BALLS, canonical


ARMS = ("A", "E", "S", "T", "R")


class Context(NamedTuple):
    environment: tuple
    surplus: np.ndarray
    replacement: np.ndarray
    candidates: int


def prefix_xi(xi, inn, ids, n):
    active = set(xi)
    seen = set()
    for over in inn["overs"][:n]:
        for b in over["deliveries"]:
            for sub in b.get("replacements", {}).get("match", []):
                if sub["team"] == inn["team"]:
                    active.discard(ids[sub["out"]])
                    active.add(ids[sub["in"]])
            seen.update([ids[b["batter"]], ids[b["non_striker"]]])
    return sorted(active - seen), len(seen) + 1


def surplus_grid(table, par, state):
    # A miscounted seventh legal delivery can occur in historical training.
    balls = 6 * (20 - state.n) - np.arange(7)
    used = 1 - table[balls, state.w : 10] / table[120, 0]
    return state.score - par * used


class ParHistory(DistributionHistory):
    def __init__(self, matches):
        super().__init__()
        self.pars = {
            id(m): v[0] for (_, m), (_, v) in zip(matches, levels(matches), strict=True)
        }
        self.ground = defaultdict(lambda: np.zeros(2))
        self.entries = Counter()
        self.resource = Resource()
        self.year = None

    def prepare(self, m):
        super().prepare(m)
        self.match = m
        info = m["info"]
        year = int(info["dates"][0][:4])
        if year != self.year:
            self.table = self.resource.table()
            self.year = year
        n, res = self.ground[canonical(info["venue"])]
        self.env = (self.pars[id(m)], res / (n + PRIOR_BALLS), int(year >= 2023))
        self.xi = fixture(m)["xi"]

    def update(self, m):
        super().update(m)
        info = m["info"]
        ids = info["registry"]["people"]
        for inn in m["innings"][:2]:
            seen = set()
            for o in inn["overs"]:
                for b in o["deliveries"]:
                    for name in (b["batter"], b["non_striker"]):
                        if name not in seen:
                            seen.add(name)
                            self.entries[ids[name], len(seen)] += 1
        history = transitions(m)
        if history:
            self.resource.update(history)
            total = sum(row[-1] for row in history)
            self.ground[canonical(info["venue"])] += (
                120,
                120 * (total - self.pars[id(m)]),
            )

    def features(self, state, p):
        base = super().features(state, p)
        if state.target is not None:
            return (*base, Context((0, 0, 0), np.zeros((6, 10)), np.zeros(8), 0))
        inn = self.match["innings"][0]
        ids = self.match["info"]["registry"]["people"]
        pool, slot = prefix_xi(self.xi[team(inn["team"])], inn, ids, state.n)
        replacement = np.zeros(8)
        if pool:
            vectors = [self.vector(0, u, phase(state.n)) for u in pool]
            replacement = np.average(
                vectors, axis=0, weights=[1 + self.entries[u, slot] for u in pool]
            )
        grid = surplus_grid(self.table, sum(self.env[:2]), state)
        return (*base, Context(self.env, grid, replacement, len(pool)))


def actors(r, arm):
    x = r[6]
    ctx = r[-2]
    if arm == "R":
        x = x.copy()
        x[2, 7:15] = ctx.replacement
    elif arm != "A":
        x = np.column_stack((x, np.tile(ctx.environment, (3, 1))))
    return x


def path_features(r, updates, arm):
    if arm not in ("S", "T"):
        return updates
    first = not r[8]
    extra = np.zeros((len(updates), 1 if arm == "S" else 2))
    if first:
        legal, falls = updates[:, [0, 2]].astype(int).T
        extra[:, 0] = r[-2].surplus[legal, falls] + updates[:, 1]
        if arm == "T":
            extra[:, 1] = updates[:, 1]
    return np.column_stack((updates, extra))


def fit(train, test, arm):
    _, labels, updates, starts, sizes = attempts(train)
    design = []
    for r, i, n in zip(train, starts, sizes, strict=True):
        ids = [a for a, _ in r[-1]]
        design.append(
            np.column_stack(
                (actors(r, arm)[ids], path_features(r, updates[i : i + n, :6], arm))
            )
        )
    scale, model = fitted(np.vstack(design), slice(None), labels)
    x = np.vstack([actors(r, arm) for r in test])
    width = len(scale.scale_) - x.shape[1]
    zeros = np.zeros((len(x), width))
    logits = model.decision_function(scale.transform(np.column_stack((x, zeros))))
    slopes = model.coef_[:, -width:] / scale.scale_[-width:]
    return logits.reshape(-1, 3, 7), slopes


def law(slopes, ctx, first):
    dynamic = slopes[:, :6].copy()
    offsets = np.zeros((6, 10, 7))
    if first and slopes.shape[1] > 6:
        # Live surplus = entry score - branch par + runs in this over.
        dynamic[:, 1] += slopes[:, 6:].sum(axis=1)
        offsets = ctx.surplus[:6, :, None] * slopes[:, 6]
    return dynamic, offsets


def forecast(events, weights, models, opening, need, left, n, ctx):
    pmfs = []
    maximum = 0.0
    for base, slopes in models:
        dynamic, offsets = law(slopes, ctx, not need)
        joint, _, lost = propagate(
            base, events, weights, opening, need, left, dynamic, 6 * (20 - n), offsets
        )
        if not np.isclose(joint.sum() + lost, 1, atol=1e-9, rtol=0) or lost >= 1:
            raise ValueError("Mass mismatch")
        maximum = max(maximum, lost)
        pmfs.append(joint / joint.sum())
    return np.stack(pmfs), maximum


def summary(games, tails):
    means = np.array([np.mean(v, axis=0) for v in games.values()])
    delta = means[:, [3, 1, 2, 3, 4]] - means[:, [0, 0, 1, 2, 0]]
    draws = bootstrap(games) @ delta.reshape(len(games), -1) / len(games)
    lo, hi = np.quantile(draws, [0.025, 0.975], axis=0).reshape(2, 5, 2)
    rates = np.mean(tails, axis=0)
    return dict(
        matches=len(games),
        overs=len(tails),
        scores=means.mean(axis=0).tolist(),
        calibration=dict(zip(TAILS, rates.tolist(), strict=True)),
        change=delta.mean(axis=0).tolist(),
        low=lo.tolist(),
        high=hi.tolist(),
        passed=bool(
            (hi[0] < 0).all()
            and abs(rates[0, 3] - rates[0, -1]) < abs(rates[0, 0] - rates[0, -1])
        ),
    )


def run(matches, ref):
    h = ParHistory(matches)
    rows = list(panel(matches, h, extension=h))
    games = defaultdict(lambda: defaultdict(list))
    tails = defaultdict(list)
    exposure = []
    maximum = 0.0
    example = None
    with ThreadPoolExecutor(max_workers=3) as pool:
        for year in range(2018, 2027):
            train = [r for r in rows if int(r[2][:4]) < year]
            test = [r for r in rows if int(r[1][:4]) == year and r[5]]
            events, weights = kernel(Counter(e for r in train for _, e in r[-1]))
            fits = [fit(train, test, arm) for arm in ARMS]
            jobs = [
                pool.submit(
                    forecast, events, weights, [(x[j], s) for x, s in fits], *r[7:12]
                )
                for j, r in enumerate(test)
            ]
            for r, job in zip(test, jobs, strict=True):
                joint, omitted = job.result()
                maximum = max(maximum, omitted)
                crps, brier, risks = scores(joint, *r[4][0])
                for group in ("all", "chase" if r[8] else "first"):
                    games[group]["ipl", year, r[0]].append(
                        np.column_stack((crps, brier))
                    )
                    tails[group].append(risks)
                if not r[8]:
                    exposure.append(sum(a == 2 for a, _ in r[-1]))
                    if r[0] == "1136620" and r[10] == 9:
                        example = dict(
                            environment=r[11].environment,
                            surplus=r[11].surplus[0, 0],
                            candidates=r[11].candidates,
                            risks=risks.tolist(),
                        )
            print(year, len(test), flush=True)
    result = {g: summary(v, tails[g]) for g, v in games.items()}
    if len(games["all"]) != ref["matches"] or len(tails["all"]) != ref["overs"]:
        raise ValueError("Different panel")
    np.testing.assert_allclose(
        result["all"]["scores"][0], np.array(ref["scores"])[[2, 5]], rtol=0, atol=1e-9
    )
    result.update(
        max_omitted=maximum,
        example=example,
        actor2_attempts=sum(exposure),
        actor2_overs=sum(v > 0 for v in exposure),
    )
    return result


if __name__ == "__main__":
    with threadpool_limits(1):
        result = run(
            load("ipl_json.zip"), json.loads(Path("dynamic-ipl.json").read_bytes())
        )
    Path("first-par.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    print(result["first"])
