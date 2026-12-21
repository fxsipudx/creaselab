"""Order versus average: five-over first-innings forecasts frozen at 15."""

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import permutations
from pathlib import Path
from zlib import crc32

import numpy as np
from numba import njit
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from announced_bowler import performance_rates
from captain_context import bootstrap
from cricket import load
from delivery_study import fitted
from deployment import fit, panel, path_draws, paths, weights
from deployment_runs import earlier
from distribution_study import run_crps
from first_par import ParHistory
from over_dependence import prefixes
from over_kernel import MAX_ILLEGAL, event, kernel
from over_scenarios import band_rates
from remaining_depth import active_prefixes, snapshot
from replay_clock import chronological
from resource_value import transitions
from strike_hazard import catch_counts, catch_table, ipl_rule
from two_over_kernel import event_table, play


ORDERS = np.array(list(permutations(range(5))))


@dataclass
class Start:
    base: list
    resource: float
    outcome: int
    ordered: np.ndarray
    oracle: np.ndarray | None
    initial: tuple


def actors(s, h):
    pair = list(s.pair) + [None] * (2 - len(s.pair))
    bat = np.zeros((3, 2))
    faced = np.zeros(3, dtype=np.int64)
    for i, p in enumerate(pair):
        if p is not None:
            bat[i] = band_rates(h.residuals["bat", p], 2)
            faced[i] = s.faced[p]
    opening = pair.index(s.striker) if s.striker in s.pair else -1
    return bat, faced, opening


def capture(matches, choices):
    """Separate first-five-over inputs from training-only delivery records."""
    history = ParHistory(matches)
    starts = {}
    attempts = defaultdict(list)
    for mid, m in chronological(matches, history.update):
        history.prepare(m)
        rows = transitions(m)
        inn = m["innings"][0]
        if not rows or inn.get("penalty_runs"):
            continue
        ids = m["info"]["registry"]["people"]
        year = history.year

        def rate(p):
            return performance_rates(history.residuals["bowl", p], 2)

        for s, waiting, slot, field in active_prefixes(m, history.xi, Counter(), 19):
            if s.n < 15:
                continue
            bat, faced, opening = actors(s, history)
            if s.n == 15 and year >= 2011:
                row, labels = choices[mid]
                if row.names != tuple(sorted(field)) or year != row.year:
                    raise ValueError("Roster mismatch")
                entry = snapshot(
                    mid,
                    history,
                    s,
                    waiting,
                    slot,
                    field,
                    sum(e[-1] for e in rows) - s.score,
                )
                starts[mid] = (
                    entry.blocks[0],
                    entry.resource,
                    entry.outcome,
                    np.stack([rate(p) for p in row.names]),
                    np.stack([rate(p) for p in labels]) if len(labels) == 5 else None,
                    (s.score, s.w, bat, faced, opening),
                )
            if s.n >= len(inn["overs"]):
                break
            balls = inn["overs"][s.n]["deliveries"]
            bowling = rate(ids[balls[0]["bowler"]])
            events = [
                (
                    s.pair.index(ids[b["batter"]]) if ids[b["batter"]] in s.pair else 2,
                    event(b),
                )
                for b in balls
            ]
            for (a, e), extra in zip(events, prefixes(events, 0, s.n), strict=True):
                # Seven entry features, four bowling rates, six dynamic slopes.
                x = [
                    s.n,
                    s.w,
                    s.w**2,
                    s.score / s.n,
                    np.log1p(faced[a]),
                    *bat[a],
                    *bowling,
                    *extra[:6],
                ]
                attempts[year].append((x, e))
    if starts.keys() != choices.keys():
        raise ValueError("Incomplete over-15 panel")
    return starts, attempts


def delivery_law(train, rule):
    x, events = zip(*train)
    table = catch_table(event_table(*kernel(Counter(events))), rule["fraction"])
    scale, model = fitted(np.asarray(x), slice(None), np.array([e[0] for e in events]))
    coef = model.coef_ / scale.scale_
    return table, coef, model.intercept_ - coef @ scale.mean_


@njit
def simulate(table, coef, bias, score, w, bat, faced, opening, rotation, skill, u):
    """Same legal path and ball uniforms, differing only in bowler-rate order."""
    result = np.full((len(rotation), 2), -1, dtype=np.int64)
    slopes = coef[:, 11:]
    base = np.empty((3, 7))
    for i in range(len(rotation)):
        avg = np.zeros(4)
        for p in rotation[i]:
            avg += skill[p] / 5
        for arm in range(2):
            a = opening if opening >= 0 else int(u[i, 0] < 0.5)
            b = 1 - a
            fa, fb = faced[a], faced[b]
            total = 0
            lost = w
            for t in range(5):
                n = 15 + t
                ability = avg if arm == 0 else skill[rotation[i, t]]
                for k in range(7):
                    c = coef[k]
                    common = (
                        bias[k]
                        + c[0] * n
                        + c[1] * lost
                        + c[2] * lost**2
                        + c[3] * (score + total) / n
                    )
                    for j in range(4):
                        common += ability[j] * c[7 + j]
                    for j in range(3):
                        who = a if j == 0 else b if j == 1 else 2
                        f = fa if j == 0 else fb if j == 1 else 0
                        base[j, k] = (
                            common
                            + c[4] * np.log1p(f)
                            + c[5] * bat[who, 0]
                            + c[6] * bat[who, 1]
                        )
                offset = 1 + t * (6 + MAX_ILLEGAL)
                # play uses local slots; map survivors back to original batters.
                r, falls, left, right, fa, fb, _ = play(
                    u[i, offset:],
                    base,
                    slopes,
                    table,
                    6 * (5 - t),
                    0,
                    0,
                    10 - lost,
                    0,
                    1,
                    fa,
                    fb,
                )
                if r < 0:
                    total = -1
                    break
                old = (a, b, 2)
                a, b = old[left], old[right]
                total += r
                lost += falls
                if lost == 10:
                    break
            result[i, arm] = total
    return result


def connected(mid, law, initial, rotation, skill, target):
    rng = np.random.default_rng(crc32(("death:" + mid).encode()))
    u = rng.random((len(rotation), 1 + 5 * (6 + MAX_ILLEGAL)))
    runs = simulate(*law, *initial, rotation, skill, u)
    valid = (runs >= 0).all(axis=1)
    keep = runs[valid]
    halves = [x[(x >= 0).all(axis=1)].mean(axis=0) for x in np.split(runs, 2)]
    crps = [run_crps(np.bincount(v) / len(v), target) for v in keep.T]
    return np.r_[keep.mean(axis=0), crps, np.ravel(halves), 1 - valid.mean()]


def design(r, arm):
    if arm == "A":
        return np.array(r.base)
    rates = r.oracle if arm.startswith("O") else r.ordered
    avg = rates.mean(axis=0)
    if arm in ("B", "OB"):
        return np.r_[r.base, avg]
    return np.r_[r.base, avg, (rates - avg).ravel()]


def regression(train, test, oracle=False):
    arms = ["A", "B", "C"] + (["OB", "OC"] if oracle else [])
    y = [r.outcome - r.resource for r in train]
    offset = np.array([r.resource for r in test])
    errors = []
    for arm in arms:
        x = np.stack([design(r, arm) for r in train])
        z = np.stack([design(r, arm) for r in test])
        model = make_pipeline(StandardScaler(), Ridge(alpha=100)).fit(x, y)
        target = np.array([r.outcome for r in test])
        errors.append(((model.predict(z) + offset).clip(0) - target) ** 2)
        if arm == "C":
            shuffled = np.repeat(z[:, None, :], len(ORDERS), axis=1)
            shuffled[:, :, -20:] = (
                z[:, -20:].reshape(len(z), 5, 4)[:, ORDERS].reshape(len(z), 120, 20)
            )
            prediction = model.predict(shuffled.reshape(-1, z.shape[1])).reshape(
                len(z), -1
            )
            losses = ((prediction + offset[:, None]).clip(0) - target[:, None]) ** 2
            np.testing.assert_allclose(losses[:, 0], errors[-1], atol=1e-9)
            errors.append(losses.mean(axis=1))
    return np.column_stack(errors)


def summary(games, oracle=False):
    x = np.stack(list(games.values()))
    early = np.array([y < 2026 for _, y, _ in games])
    draws = bootstrap(games).astype(float)
    pairs = {"C-B": (2, 1), "C-A": (2, 0), "C-shuffle": (2, 3)}
    if oracle:
        pairs.update({"OC-OB": (5, 4), "OC-C": (5, 2), "OC-A": (5, 0)})
    else:
        pairs.update(
            {
                "D-mean": (5, 4),
                "D-A": (5, 0),
                "D-C": (5, 2),
                "crps": (7, 6),
                "half1": (9, 8),
                "half2": (11, 10),
            }
        )
    out = dict(matches=len(x), rmse=np.sqrt(x[:, :6].mean(axis=0)).tolist())
    for name, (i, j) in pairs.items():
        d = x[:, i] - x[:, j]
        lo, hi = np.quantile(draws @ d / len(x), [0.025, 0.975])
        out[name] = dict(
            change=float(d.mean()),
            low=float(lo),
            high=float(hi),
            without2026=float(d[early].mean()),
        )
    if not oracle:
        out["crps_levels"] = x[:, 6:8].mean(axis=0).tolist()
        out["max_rejected"] = float(x[:, -1].max())
        out["passed"] = (
            max(
                out["C-B"]["high"],
                out["C-B"]["without2026"],
                out["C-A"]["change"],
                out["C-shuffle"]["change"],
            )
            < 0
        )
        out["connected_passed"] = out["max_rejected"] < 0.01 and all(
            max(out[k]["high"], out[k]["without2026"]) < 0 for k in ("D-mean", "D-A")
        )
    return out


def run(matches, reference):
    training, tests, _ = panel(matches, first_test=2011)
    choices = {
        r.mid: (r, labels)
        for group in tests.values()
        for r, labels in group
        if r.n == 15
    }
    starts, attempts = capture(matches, choices)
    counts = catch_counts(matches)
    seasons = defaultdict(list)
    games = {}
    oracle = {}
    for year in sorted(tests):
        beta = fit(earlier(training, year))
        if year >= 2018:
            law = delivery_law(earlier(attempts, year), ipl_rule(year, counts))
        extra = []
        keys = []
        for r, _ in tests[year]:
            if r.n != 15:
                continue
            mid = r.mid
            base, resource, target, skill, actual, initial = starts[mid]
            u, rng = path_draws(r)
            rotations = paths(r.quota, r.previous, weights(r, beta), u, rng)[2]
            p = np.stack(
                [
                    np.bincount(col, minlength=len(r.names)) / len(u)
                    for col in rotations.T
                ]
            )
            seasons[year].append(
                Start(base, resource, target, p @ skill, actual, initial)
            )
            if year >= 2018:
                saved = reference[mid + ":15"]
                if tuple(saved["names"]) != r.names:
                    raise ValueError("Roster mismatch")
                np.testing.assert_array_equal(p, saved["probabilities"])
                keys.append(("ipl", year, mid))
                sim = connected(mid, law, initial, rotations, skill, target)
                sim[[0, 1, 4, 5, 6, 7]] = (sim[[0, 1, 4, 5, 6, 7]] - target) ** 2
                extra.append(sim)
        print(year, len(seasons[year]), flush=True)
        if year < 2018:
            continue
        train = earlier(seasons, year)
        test = seasons[year]
        errors = regression(train, test)
        games.update(zip(keys, np.column_stack((errors, extra)), strict=True))
        subset = [r for r in test if r.oracle is not None]
        matched = [k for k, r in zip(keys, test, strict=True) if r.oracle is not None]
        oracle.update(
            zip(
                matched,
                regression([r for r in train if r.oracle is not None], subset, True),
                strict=True,
            )
        )
    if (len(games), len(oracle)) != (590, 572):
        raise ValueError("Population changed")
    return dict(primary=summary(games), oracle=summary(oracle, True))


if __name__ == "__main__":
    with threadpool_limits(1):
        report = run(
            load("ipl_json.zip"),
            json.loads(Path("deployment.json").read_bytes())["forecasts"],
        )
    Path("death-order.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(report)
