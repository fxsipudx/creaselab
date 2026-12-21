"""Annual IPL deployment replay: fixed-cutoff probabilities of future starters."""

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from zlib import crc32

import numpy as np
from numba import njit
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import fixture, load
from feasible_reserve import workloads
from over_data import History, phase, rates
from over_study import fit_choice
from remaining_depth import active_prefixes
from replay_clock import chronological
from resource_value import transitions


CUTOFFS = (6, 10, 15)
PATHS = 4096
ROLE_WIDTH = 6


@dataclass
class Start:
    year: int
    mid: str
    n: int
    names: tuple
    quota: np.ndarray
    previous: np.ndarray
    roles: np.ndarray
    pressure: float


def start(mid, year, s, field, h, spells):
    names = tuple(sorted(field))
    quota = np.array([4 - s.used[p] for p in names])
    previous = np.array([spells.get(p, -1) for p in names])
    # Even spending one distinct quota per step leaves at least two
    # candidates before blocking the preceding starter, for every suffix.
    if quota.sum() - (19 - s.n) <= 4 or not np.any((quota > 0) & (previous != s.n)):
        raise ValueError("Insufficient active pool for unrestricted continuation")
    roles = []
    for t in range(s.n, 20):
        band = phase(t)
        block = []
        for p in names:
            attempts = h.phases[p, band]
            total = sum(h.phases[p, i][0] for i in range(3))
            block.append(
                [
                    np.log1p(total),
                    np.log1p(attempts[0]),
                    np.log1p(h.usage[p, t]),
                    attempts[0] / (30 + total),
                    *rates(attempts, 100),
                ]
            )
        roles.append(block)
    pressure = float(s.w >= 3 or s.score < 7 * s.n)
    return Start(year, mid, s.n, names, quota, previous, np.array(roles), pressure)


def design(roles, quota, gap, death, pressure):
    used = 4 - quota
    share = roles[..., 3]
    return np.concatenate(
        (
            roles,
            np.stack(
                [
                    used,
                    used == 0,
                    used == 3,
                    gap,
                    gap == 2,
                    used * death,
                    share * used,
                    share * pressure,
                    share * death,
                    share * gap,
                ],
                axis=-1,
            ),
        ),
        axis=-1,
    )


def training_row(row, actual):
    eligible = (row.quota > 0) & (row.previous != row.n)
    names = np.array(row.names)[eligible].tolist()
    if actual not in names:
        return None
    gap = np.where(row.previous < 0, 0, row.n + 1 - row.previous)
    x = design(row.roles[0], row.quota, gap, row.n >= 15, row.pressure)
    return x[eligible], names.index(actual)


def panel(matches, first_test=2018):
    h = History()
    training = defaultdict(list)
    tests = defaultdict(list)
    skips = Counter()
    for mid, m in chronological(matches, h.update):
        info = m["info"]
        year = int(info["dates"][0][:4])
        if year != int(info["dates"][-1][:4]):
            raise ValueError("Cross-year training label")
        if not transitions(m) or m["innings"][0].get("penalty_runs"):
            continue
        ids = info["registry"]["people"]
        overs = m["innings"][0]["overs"]
        spells = {}
        for s, _, _, field in active_prefixes(m, fixture(m)["xi"], skips, 19):
            for o in overs[: s.n]:
                for b in o["deliveries"]:
                    spells[ids[b["bowler"]]] = o["over"] + 1
            row = start(mid, year, s, field, h, spells)
            # These labels never travel to the path generator.
            labels = tuple(ids[o["deliveries"][0]["bowler"]] for o in overs[s.n : 20])
            if year >= first_test and s.n in CUTOFFS:
                tests[year].append((row, labels))
            if labels:
                example = training_row(row, labels[0])
                if example is None:
                    skips["unavailable training starter"] += 1
                else:
                    training[year].append(example)
    return training, tests, skips


def fit(examples):
    matrices, labels = zip(*examples)
    sizes = np.array(list(map(len, matrices)))
    starts = sizes.cumsum() - sizes
    x = np.vstack(matrices)
    beta = []
    for width in (ROLE_WIDTH, x.shape[1]):
        scale, b = fit_choice(x[:, :width], starts, starts + labels)
        # The shared intercept cancels within each softmax.
        beta.append(np.pad(b / scale.scale_, (0, x.shape[1] - width)))
    return np.column_stack(beta)


def weights(row, beta):
    # Precompute every reachable gap/quota combination for the legal paths.
    t, q, gap, p = np.indices((20 - row.n, 5, 21, len(row.names)))
    x = design(row.roles[t, p], q, gap, t + row.n >= 15, row.pressure)
    return np.exp(x @ beta)


@njit
def paths(quota, previous, w, u, rng):
    n = 20 - u.shape[1]
    result = np.empty((3, len(u), 20 - n), dtype=np.int16)
    for arm in range(3):
        for i in range(len(u)):
            for trial in range(10000):
                q = quota.copy()
                prev = previous.copy()
                for t in range(20 - n):
                    # B rejects the entire ticket permutation prefix on
                    # adjacency, not just the offending draw.
                    if arm == 0:
                        draw = rng.integers(0, q.sum())
                        p = 0
                        while draw >= q[p]:
                            draw -= q[p]
                            p += 1
                        if prev[p] == n + t:
                            break
                    else:
                        total = 0.0
                        for k in range(len(q)):
                            if q[k] and prev[k] != n + t:
                                gap = 0 if prev[k] < 0 else n + t + 1 - prev[k]
                                total += w[t, q[k], gap, k, arm - 1]
                        if total <= 0 or not np.isfinite(total):
                            raise ValueError("Invalid choice law")
                        draw = u[i, t] * total
                        p = -1
                        for k in range(len(q)):
                            if q[k] and prev[k] != n + t:
                                p = k
                                gap = 0 if prev[k] < 0 else n + t + 1 - prev[k]
                                draw -= w[t, q[k], gap, k, arm - 1]
                                if draw < 0:
                                    break
                    if p < 0 or not q[p] or prev[p] == n + t:
                        raise ValueError("Illegal continuation")
                    result[arm, i, t] = p
                    q[p] -= 1
                    prev[p] = n + t + 1
                else:
                    break
            else:
                raise ValueError("Ticket rejection budget exhausted")
    return result


def path_draws(row):
    rng = np.random.default_rng(crc32(repr((row.mid, row.n)).encode()))
    return rng.random((PATHS, 20 - row.n)), rng


def forecast(row, beta):
    u, rng = path_draws(row)
    sample = paths(row.quota, row.previous, weights(row, beta), u, rng)
    halves = np.zeros((2, 4, 20 - row.n, len(row.names)))
    halves[:, 0] = row.quota / row.quota.sum()
    for i, arm in enumerate(sample, 1):
        for j, part in enumerate(np.split(arm, 2)):
            for t, col in enumerate(part.T):
                halves[j, i, t] = np.bincount(col, minlength=len(row.names)) / len(col)
    np.testing.assert_allclose(halves.sum(axis=-1), 1, atol=1e-12, rtol=0)
    mean = halves.mean(axis=0)
    death = sample[2, :, -5:]
    counts = np.stack(
        [(sample[2] == k).sum(axis=1) for k in range(len(row.names))], axis=1
    )
    exhausted = (counts == row.quota).mean(axis=0)
    return np.concatenate((mean[None], halves)), exhausted, death


def losses(names, p, labels):
    # A future substitute outside the cutoff pool has true class OTHER.
    scores = []
    for t, name in enumerate(labels):
        prob = p[:, :, t]
        hit = prob[:, :, names.index(name)] if name in names else 0.0
        scores.append(1 + (prob**2).sum(axis=-1) - 2 * hit)
    return np.array(scores)


def summary(games):
    means = np.stack(
        [np.mean([v.mean(axis=0) for v in group], axis=0) for group in games.values()]
    )
    sizes = np.array([sum(map(len, group)) for group in games.values()])
    totals = np.stack([np.concatenate(group).sum(axis=0) for group in games.values()])
    early = np.array([year < 2026 for _, year, _ in games])
    draws = bootstrap(games).astype(float)
    result = dict(matches=len(games), slots=int(sizes.sum()))
    for name, x, n in (("match", means, np.ones(len(games))), ("slot", totals, sizes)):
        delta = x[:, :, -1:] - x[:, :, :3]
        lo, hi = np.quantile(
            (draws @ delta[:, 0]) / (draws @ n)[:, None], [0.025, 0.975], axis=0
        )
        result[name] = dict(
            brier=(x[:, 0].sum(axis=0) / n.sum()).tolist(),
            changes=(delta.sum(axis=0) / n.sum()).tolist(),
            low=lo.tolist(),
            high=hi.tolist(),
            without2026=(delta[early, 0].sum(axis=0) / n[early].sum()).tolist(),
        )
    return result


def run(matches):
    training, tests, skips = panel(matches)
    groups = defaultdict(lambda: defaultdict(list))
    examples = []
    audit = Counter()
    forecasts = {}
    distance = defaultdict(list)
    errors = []
    final = None
    for year in sorted(training):
        if year in tests:
            beta = fit(examples)
            print(year, len(examples), flush=True)
            for r, labels in tests[year]:
                key = f"{r.mid}:{r.n}"
                if key in forecasts:
                    raise ValueError("Duplicate checkpoint")
                audit[str(r.n)] += 1
                audit["unreached"] += 20 - r.n - len(labels)
                audit["outside"] += sum(p not in r.names for p in labels)
                audit["unused"] += sum(
                    p in r.names and bool(r.previous[r.names.index(p)] < 0)
                    for p in labels
                )
                probs, exhausted, death = forecast(r, beta)
                forecasts[key] = dict(
                    names=r.names,
                    probabilities=probs[0, 3].tolist(),
                    expected_death=probs[0, 3, -5:].sum(axis=0).tolist(),
                    exhausted=exhausted.tolist(),
                )
                exact = workloads(
                    r.quota.tolist(), (r.previous == r.n).tolist(), 20 - r.n
                )[1]
                b = probs[0, 1]
                errors.extend(
                    (np.stack([b[:-5].sum(0), b[-5:].sum(0)], axis=1) - exact).ravel()
                )
                if r.mid == "1136620" and r.n == 10:
                    final = dict(
                        **forecasts[key],
                        death_paths=Counter(
                            ",".join(r.names[j] for j in path) for path in death
                        ),
                    )
                loss = losses(r.names, probs, labels)
                for i, v in enumerate(loss):
                    distance[i + 1].append(v[0])
                for group, part in (
                    ("later", loss[1:]),
                    ("all", loss),
                    ("next", loss[:1]),
                    ("death", loss[15 - r.n :]),
                    (str(r.n), loss[1:]),
                ):
                    if len(part):
                        groups[group]["ipl", year, r.mid].append(part)
        examples.extend(training[year])
    if [audit[str(k)] for k in CUTOFFS] != [592, 591, 590]:
        raise ValueError(audit)
    scores = {k: summary(v) for k, v in groups.items()}
    main = scores["later"]["match"]
    passed = max(main["high"] + main["without2026"] + sum(main["changes"][1:], [])) < 0
    return dict(
        scores=scores,
        passed=passed,
        counts=audit,
        skips=skips,
        legal_phase_mae=float(np.mean(np.abs(errors))),
        distance={k: np.mean(v, axis=0).tolist() for k, v in distance.items()},
        final=final,
        forecasts=forecasts,
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        report = run(load("ipl_json.zip"))
    Path("deployment.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(report["scores"]["later"])
