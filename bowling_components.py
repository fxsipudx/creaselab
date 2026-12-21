"""Frozen outcome-component forecasting experiment for first-N bowling blocks."""

import argparse
import hashlib
import json
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple

import numpy as np
from threadpoolctl import threadpool_limits

from cricket import balls, load
from over_data import CREDIT, charge, phase
from replay_clock import chronological
from scoreboard import LEAGUES


CLASSES = ("illegal", "wicket", "dot", "one", "four", "six", "other")
ARMS = ("P", "A", "R", "F", "S", "C")
CONTRASTS = (("C", "A"), ("C", "R"), ("C", "S"), ("C", "F"), ("C", "P"), ("S", "A"))
NS = (30, 60, 120, 240, 480)
PRIOR = np.array([0.04, 0.05, 0.34, 0.38, 0.10, 0.05, 0.04])
VALUE_PRIOR = np.array([1.2, 0.0, 0.0, 1.0, 4.0, 6.0, 2.1])
PSEUDO = 100.0
HALF_LIFE = 730.0
FOLLOW = timedelta(days=365)
EPOCH = date(2018, 1, 1).toordinal()
WIDTHS = dict(P=0, A=7, R=9, F=7, S=8, C=15)
WICKET = CLASSES.index("wicket")


def classify(ball):
    extras = ball.get("extras", {})
    if {"wides", "noballs"}.intersection(extras):
        return 0
    if any(w["kind"] in CREDIT for w in ball.get("wickets", [])):
        return 1
    runs, _ = charge(ball)
    if runs == 0:
        return 2
    if runs == 1:
        return 3
    if runs in (4, 6) and not ball["runs"].get("non_boundary"):
        return 4 if runs == 4 else 5
    return 6


class NormClock:
    def __init__(self):
        self.keys = []
        self.entries = []
        self.through = 0
        self._recompute()

    def _add(self, end, counts, charged):
        factor = 2.0 ** ((end - EPOCH) / HALF_LIFE)
        self.weighted += counts * factor
        self.seen += counts.sum(axis=0)
        self.charged += charged

    def _recompute(self):
        self.weighted = np.zeros((3, 7))
        self.seen = np.zeros(7)
        self.charged = np.zeros(7)
        for end, counts, charged in self.entries:
            self._add(end, counts, charged)

    def update(self, m, mid):
        info = m["info"]
        end = date.fromisoformat(info["dates"][-1]).toordinal()
        key = end, str(mid)
        counts = np.zeros((3, 7))
        charged = np.zeros(7)
        for _, over, ball in balls(m):
            c = classify(ball)
            counts[phase(over), c] += 1
            charged[c] += charge(ball)[0]
        pos = bisect_right(self.keys, key)
        self.keys.insert(pos, key)
        self.entries.insert(pos, (end, counts, charged))
        if pos == len(self.entries) - 1:
            self._add(end, counts, charged)
        else:
            self._recompute()
        self.through = max(self.through, end)

    def freeze(self, start):
        day = start.toordinal() if isinstance(start, date) else date.fromisoformat(start).toordinal()
        if self.through >= day:
            raise ValueError("Norm history crosses match start")
        counts = self.weighted * 2.0 ** (-(day - EPOCH) / HALF_LIFE)
        pooled_counts = counts.sum(axis=0)
        pooled = (pooled_counts + PSEUDO * PRIOR) / (pooled_counts.sum() + PSEUDO)
        phase_counts = counts.sum(axis=1)
        norms = (counts + PSEUDO * pooled) / (phase_counts[:, None] + PSEUDO)
        values = (self.charged + PSEUDO * VALUE_PRIOR) / (self.seen + PSEUDO)
        return norms, values


Norms = NormClock


class Attempt(NamedTuple):
    start: date
    end: date
    mid: str
    phase: int
    cls: int
    runs: float
    norm: np.ndarray
    norms: np.ndarray
    values: np.ndarray


@dataclass(frozen=True)
class Block:
    league: str
    player: str
    origin: date
    deadline: date
    n: int
    norms: np.ndarray
    values: np.ndarray
    z: np.ndarray
    r: float
    w: float
    prefix_shares: np.ndarray
    target_phase: np.ndarray
    target_class: np.ndarray
    target_runs: np.ndarray
    open: bool
    past: np.ndarray
    future: np.ndarray | None
    match_end: date | None = None


def careers(matches):
    clock = NormClock()
    records = defaultdict(list)
    snapshots = {}
    mids = {id(m): mid for mid, m in matches}
    for mid, m in chronological(matches, lambda x: clock.update(x, mids.get(id(x)))):
        info = m["info"]
        start, end = map(date.fromisoformat, (info["dates"][0], info["dates"][-1]))
        norms, values = clock.freeze(start)
        snapshots[mid] = (norms, values)
        ids = info["registry"]["people"]
        for _, over, ball in balls(m):
            player = ids.get(ball["bowler"])
            history = records[player]
            if not player or (history and history[-1].mid != mid and history[-1].end >= start):
                raise ValueError("Missing identity or ambiguous match order")
            p = phase(over)
            history.append(Attempt(
                start, end, mid, p, classify(ball), float(charge(ball)[0]),
                norms[p], norms, values,
            ))
    end = max((date.fromisoformat(m["info"]["dates"][-1]) for _, m in matches), default=date.min)
    return records, snapshots, end


def residual_rates(events):
    if not events:
        return None
    actual = np.zeros((len(events), 7))
    actual[np.arange(len(events)), [a.cls for a in events]] = 1.0
    return (actual - np.stack([a.norm for a in events])).mean(axis=0)


def landmark(league, player, events, n, archive_end):
    if len(events) < n or n <= 0:
        raise ValueError("Insufficient prefix")
    prefix = events[:n]
    last = prefix[-1]
    origin = last.start
    deadline = origin + FOLLOW
    future = [a for a in events[n:] if a.start > last.end and a.end <= deadline][:60]
    counts = np.bincount([a.cls for a in prefix], minlength=7).astype(float)
    e = np.mean([a.norm for a in prefix], axis=0)
    z = np.log((counts + PSEUDO * e) / ((n + PSEUDO) * e))
    r = sum(a.runs - float(a.norm @ a.values) for a in prefix) / (n + PSEUDO)
    w = sum(float(a.cls == WICKET) - a.norm[WICKET] for a in prefix) / (n + PSEUDO)
    shares = np.bincount([a.phase for a in prefix], minlength=3) / n
    return Block(
        league, player, origin, deadline, n, last.norms.copy(), last.values.copy(),
        z, float(r), float(w), shares,
        np.array([a.phase for a in future], dtype=int),
        np.array([a.cls for a in future], dtype=int),
        np.array([a.runs for a in future], dtype=float),
        deadline > archive_end, residual_rates(prefix), residual_rates(future), last.end,
    )


def block_key(b):
    return b.league, b.origin, b.player, b.n


def ordered(blocks):
    return sorted(blocks, key=block_key)


def league_blocks(matches, league, ns=NS):
    records, _, archive_end = careers(matches)
    result = []
    for player in sorted(records):
        events = records[player]
        for n in ns:
            if len(events) >= n:
                result.append(landmark(league, player, events, n, archive_end))
    return ordered(result), archive_end


def ridge(arm):
    if arm == "P":
        return np.zeros(0)
    if arm in ("A", "F"):
        return np.full(7, 0.25)
    if arm == "R":
        return np.r_[np.full(7, 0.25), np.full(2, 100.0)]
    if arm == "S":
        return np.r_[np.full(7, 0.25), 100.0]
    if arm == "C":
        return np.r_[np.full(7, 0.25), 100.0, np.full(7, 0.25)]
    raise ValueError(f"Unknown arm {arm}")


def design(arm, block):
    if arm not in ARMS:
        raise ValueError(f"Unknown arm {arm}")
    eye = np.eye(7)
    z = np.asarray(block.z, dtype=float)
    if arm == "P":
        return np.zeros(7), np.zeros((7, 0))
    if arm == "A":
        return np.zeros(7), eye
    if arm == "F":
        return z.copy(), eye
    if arm == "R":
        wicket = np.zeros(7)
        wicket[WICKET] = block.w
        return np.zeros(7), np.column_stack((eye, block.r * block.values, wicket))
    if arm == "S":
        return np.zeros(7), np.column_stack((eye, z))
    return np.zeros(7), np.column_stack((eye, z, np.diag(z)))


def target_counts(block):
    counts = np.zeros((3, 7))
    if len(block.target_class):
        np.add.at(counts, (block.target_phase, block.target_class), 1.0)
    return counts


def training_blocks(blocks, year):
    cutoff = date(year, 1, 1)
    return ordered(b for b in blocks if b.deadline < cutoff)


def training_totals(blocks, year):
    train = training_blocks(blocks, year)
    return len(train), sum(len(b.target_class) for b in train)


def design_stack(blocks, arm):
    usable = [b for b in blocks if len(b.target_class)]
    if not usable:
        return None
    offsets, matrices = zip(*(design(arm, b) for b in usable), strict=True)
    return tuple(np.stack(x) for x in (
        [target_counts(b) for b in usable], [np.log(b.norms) for b in usable],
        offsets, matrices,
    ))


def objective(theta, counts, base, offsets, matrices, spread):
    v = np.einsum("bcp,p->bc", matrices, theta)
    eta = base + offsets[:, None, :] + v[:, None, :]
    top = eta.max(axis=2, keepdims=True)
    exp = np.exp(eta - top)
    norm = exp.sum(axis=2, keepdims=True)
    prob = exp / norm
    lse = top[:, :, 0] + np.log(norm[:, :, 0])
    total = counts.sum(axis=2)
    loss = float((total * lse).sum() - (counts * eta).sum())
    loss += 0.5 * float((theta * theta / spread).sum())
    expected = np.einsum("bp,bpc->bc", total, prob)
    residual = expected - counts.sum(axis=1)
    grad = np.einsum("bc,bcp->p", residual, matrices) + theta / spread
    outer = np.einsum("bp,bpc,bpd->bcd", total, prob, prob)
    h_v = np.zeros_like(outer)
    ix = np.arange(7)
    h_v[:, ix, ix] = expected
    h_v -= outer
    hess = np.einsum("bci,bcd,bdj->ij", matrices, h_v, matrices)
    hess += np.diag(1.0 / spread)
    return loss, grad, hess


def newton(counts, base, offsets, matrices, spread, theta=None, tol=1e-9, maxiter=100):
    if theta is None:
        theta = np.zeros(len(spread))
    if not len(spread) or not len(counts) or not counts.sum():
        return theta.copy()
    theta = theta.copy()
    limit = tol * max(1.0, float(counts.sum()))
    for _ in range(maxiter):
        loss, grad, hess = objective(theta, counts, base, offsets, matrices, spread)
        if np.linalg.norm(grad, ord=np.inf) <= limit:
            return theta
        step = np.linalg.solve(hess, grad)
        if not np.isfinite(step).all():
            raise AssertionError("Newton step is not finite")
        decrease = float(grad @ step)
        if decrease <= 0:
            raise AssertionError("Newton direction is not a descent direction")
        if decrease <= 1e-9 * max(1.0, abs(loss)):
            theta = theta - step
            continue
        scale = 1.0
        for _ in range(60):
            trial = theta - scale * step
            trial_loss, _, _ = objective(trial, counts, base, offsets, matrices, spread)
            if trial_loss <= loss - 1e-4 * scale * decrease:
                break
            scale *= 0.5
        else:
            raise AssertionError("Newton line search failed")
        theta = trial
    loss, grad, _ = objective(theta, counts, base, offsets, matrices, spread)
    if np.linalg.norm(grad, ord=np.inf) > limit:
        raise AssertionError("Newton solver did not converge")
    return theta


def fit(blocks, year, arm):
    if arm not in ARMS:
        raise ValueError(f"Unknown arm {arm}")
    train = training_blocks(blocks, year)
    stack = design_stack(train, arm)
    if stack is None:
        return np.zeros(WIDTHS[arm])
    return newton(*stack, ridge(arm))


def probabilities(eta):
    z = eta - eta.max(axis=-1, keepdims=True)
    p = np.exp(z)
    return p / p.sum(axis=-1, keepdims=True)


def predict(arm, block, theta=None):
    offset, matrix = design(arm, block)
    if theta is None:
        theta = np.zeros(matrix.shape[1])
    eta = np.log(block.norms) + offset[None, :] + (matrix @ theta)[None, :]
    return probabilities(eta)


def distributions(q, block, unknown=False):
    if unknown:
        mixture = block.prefix_shares @ q
        return np.repeat(mixture[None, :], len(block.target_class), axis=0)
    return q[block.target_phase]


def log_losses(q, block, unknown=False):
    p = distributions(q, block, unknown)
    return -np.log(p[np.arange(len(block.target_class)), block.target_class])


def crps_losses(q, block, unknown=False):
    p = distributions(q, block, unknown)
    values = np.asarray(block.values, dtype=float)
    observed = values[block.target_class]
    first = (p * np.abs(values[None, :] - observed[:, None])).sum(axis=1)
    second = np.einsum("bi,ij,bj->b", p, np.abs(values[:, None] - values[None, :]), p)
    return first - 0.5 * second


def mean_run_error(q, block, unknown=False):
    if not len(block.target_class):
        return None
    p = distributions(q, block, unknown)
    predicted = (p @ block.values).mean()
    return float((predicted - block.target_runs.mean()) ** 2)


def score_blocks(blocks, fits):
    rows = []
    for b in ordered(blocks):
        k = len(b.target_class)
        if not k:
            continue
        shape = len(ARMS), k
        row = dict(
            block=b, attempts=k,
            loss=np.empty(shape), unknown_loss=np.empty(shape),
            crps=np.empty(shape), unknown_crps=np.empty(shape),
            mse=np.empty(len(ARMS)), unknown_mse=np.empty(len(ARMS)),
        )
        for j, arm in enumerate(ARMS):
            q = predict(arm, b, fits[b.origin.year][arm])
            row["loss"][j] = log_losses(q, b)
            row["unknown_loss"][j] = log_losses(q, b, True)
            row["crps"][j] = crps_losses(q, b)
            row["unknown_crps"][j] = crps_losses(q, b, True)
            row["mse"][j] = mean_run_error(q, b)
            row["unknown_mse"][j] = mean_run_error(q, b, True)
        rows.append(row)
    return rows


def contrast_point(rows, first, second, kind="loss", equal=False):
    a, b = ARMS.index(first), ARMS.index(second)
    total = weight = 0.0
    landmark = []
    for row in rows:
        d = row[kind][a] - row[kind][b]
        if equal:
            landmark.append(float(d.mean()))
        else:
            total += float(d.sum())
            weight += row["attempts"]
    if equal:
        return float(np.mean(landmark)) if landmark else None
    return total / weight if weight else None


def contrast_points(rows, kind="loss", equal=False):
    return {f"{a}-{b}": contrast_point(rows, a, b, kind, equal) for a, b in CONTRASTS}


def bootstrap(rows, kind="loss", draws=10000, seed=42):
    if not rows:
        return None
    players = sorted({row["block"].player for row in rows})
    index = {p: i for i, p in enumerate(players)}
    sums = np.zeros((len(players), len(CONTRASTS)))
    attempts = np.zeros(len(players))
    for row in rows:
        j = index[row["block"].player]
        attempts[j] += row["attempts"]
        for k, (a, b) in enumerate(CONTRASTS):
            sums[j, k] += (row[kind][ARMS.index(a)] - row[kind][ARMS.index(b)]).sum()
    actual = sums.sum(axis=0) / attempts.sum()
    rng = np.random.default_rng(seed)
    samples = []
    for start in range(0, draws, 500):
        size = min(500, draws - start)
        draw = rng.multinomial(len(players), np.full(len(players), 1 / len(players)), size=size)
        samples.append((draw @ sums) / (draw @ attempts)[:, None])
    lo, hi = np.quantile(np.vstack(samples), [0.025, 0.975], axis=0)
    return {
        f"{a}-{b}": dict(mean=float(actual[k]), low=float(lo[k]), high=float(hi[k]))
        for k, (a, b) in enumerate(CONTRASTS)
    }


def weighted_means(rows, kind):
    attempts = sum(row["attempts"] for row in rows)
    if not attempts:
        return None
    return {
        arm: float(sum(row[kind][j].sum() for row in rows) / attempts)
        for j, arm in enumerate(ARMS)
    }


def landmark_means(rows, kind):
    return None if not rows else {arm: float(np.mean([row[kind][j].mean() for row in rows])) for j, arm in enumerate(ARMS)}


def mse_summary(rows, kind="mse"):
    if not rows:
        return None
    attempts = sum(row["attempts"] for row in rows)
    return {
        arm: dict(
            equal=float(np.mean([row[kind][j] for row in rows])),
            attempt_weighted=float(sum(row[kind][j] * row["attempts"] for row in rows) / attempts),
        )
        for j, arm in enumerate(ARMS)
    }


def summarize_rows(rows, donor=None):
    result = dict(
        landmarks=len(rows), players=len({row["block"].player for row in rows}),
        attempts=sum(row["attempts"] for row in rows),
        loss=weighted_means(rows, "loss"), unknown_loss=weighted_means(rows, "unknown_loss"),
        equal_landmark_loss=landmark_means(rows, "loss"),
        crps=weighted_means(rows, "crps"), unknown_crps=weighted_means(rows, "unknown_crps"),
        mean_run_squared_error=mse_summary(rows),
        unknown_mean_run_squared_error=mse_summary(rows, "unknown_mse"),
        contrasts=bootstrap(rows),
    )
    years = sorted({row["block"].origin.year for row in rows})
    result["omit_year"] = {
        year: contrast_points([r for r in rows if r["block"].origin.year != year])
        for year in years
        if any(r["block"].origin.year != year for r in rows)
    }
    complete = [r for r in rows if r["attempts"] == 60]
    result["complete_60"] = dict(
        landmarks=len(complete), attempts=sum(r["attempts"] for r in complete),
        contrasts=contrast_points(complete),
    )
    result["equal_landmark"] = contrast_points(rows, equal=True)
    result["unknown"] = contrast_points(rows, "unknown_loss")
    leagues = sorted({r["block"].league for r in rows})
    result["leagues"] = {}
    for league in leagues:
        subset = [r for r in rows if r["block"].league == league]
        result["leagues"][league] = dict(
            landmarks=len(subset), attempts=sum(r["attempts"] for r in subset),
            loss=weighted_means(subset, "loss"), contrasts=contrast_points(subset),
        )
    if donor is not None:
        result["donor_control"] = donor
    return result


def cohort_counts(blocks):
    recent = [b for b in blocks if b.origin.year >= 2018]
    closed = [b for b in recent if not b.open]
    counts = np.bincount([min(len(b.target_class), 60) for b in closed], minlength=61)
    return dict(
        evaluated=len(closed), zero=int(counts[0]),
        partial=int(counts[1:60].sum()), complete=int(counts[60]),
        open=sum(b.open for b in recent),
    )


def donor_losses(block, donor_z, theta, chunk=256):
    donor_z = np.asarray(donor_z, dtype=float)
    intercept = theta[:7]
    weight = theta[7] + theta[8:15]
    base = np.log(block.norms) + intercept[None, :]
    idx = block.target_phase * 7 + block.target_class
    pieces = []
    for start in range(0, len(donor_z), chunk):
        z = donor_z[start : start + chunk]
        eta = base[None, :, :] + z[:, None, :] * weight[None, None, :]
        top = eta.max(axis=2, keepdims=True)
        eta = eta - top - np.log(np.exp(eta - top).sum(axis=2, keepdims=True))
        pieces.append(-eta.reshape(len(z), 21)[:, idx])
    return np.concatenate(pieces)


def donor_control(rows, blocks, fits):
    if not rows:
        return None
    groups = defaultdict(list)
    for b in ordered(blocks):
        groups[b.league, b.origin.year].append(b)
    donor_rows = []
    for row in rows:
        b = row["block"]
        group = groups[b.league, b.origin.year]
        donors = [x.z for x in group if x is not b] or [b.z]
        losses = donor_losses(b, np.stack(donors), fits[b.origin.year]["C"])
        donor_rows.append((losses.mean(axis=0), row))
    result = {}
    for name, arm in (("donor-A", "A"), ("donor-C", "C")):
        total = weight = 0.0
        j = ARMS.index(arm)
        for losses, row in donor_rows:
            total += float((losses - row["loss"][j]).sum())
            weight += row["attempts"]
        result[name] = total / weight if weight else None
    return result


def covariance_table(rows):
    complete = [r["block"] for r in rows if r["attempts"] == 60]
    if len(complete) < 2:
        return []
    x = np.stack([b.past for b in complete])
    y = np.stack([b.future for b in complete])
    for league in sorted({b.league for b in complete}):
        ix = [i for i, b in enumerate(complete) if b.league == league]
        x[ix] -= x[ix].mean(axis=0)
        y[ix] -= y[ix].mean(axis=0)
    x -= x.mean(axis=0)
    y -= y.mean(axis=0)
    target = np.concatenate([b.target_class for b in complete])
    p = np.bincount(target, minlength=7) / len(target)
    players = sorted({b.player for b in complete})
    index = {u: i for i, u in enumerate(players)}
    count = np.zeros(len(players))
    sx, sy, sxx, syy, sxy = np.zeros((5, len(players), 7))
    for i, b in enumerate(complete):
        j = index[b.player]
        count[j] += 1
        sx[j] += x[i]
        sy[j] += y[i]
        sxx[j] += x[i] ** 2
        syy[j] += y[i] ** 2
        sxy[j] += x[i] * y[i]
    rng = np.random.default_rng(42)
    boot_cov = []
    boot_cor = []
    for _ in range(0, 10000, 500):
        draw = rng.multinomial(len(players), np.full(len(players), 1 / len(players)), size=500).astype(float)
        n = draw @ count
        mx = (draw @ sx) / n[:, None]
        my = (draw @ sy) / n[:, None]
        cov = (draw @ sxy) / n[:, None] - mx * my
        vx = (draw @ sxx) / n[:, None] - mx**2
        vy = (draw @ syy) / n[:, None] - my**2
        with np.errstate(divide="ignore", invalid="ignore"):
            cor = cov / np.sqrt(vx * vy)
        boot_cov.append(cov)
        boot_cor.append(cor)
    boot_cov = np.vstack(boot_cov)
    boot_cor = np.vstack(boot_cor)

    def interval(values):
        finite = values[np.isfinite(values)]
        if not len(finite):
            return [None, None]
        return [float(v) for v in np.quantile(finite, [0.025, 0.975])]

    table = []
    for c, name in enumerate(CLASSES):
        covariance = float((x[:, c] * y[:, c]).mean())
        variance = float((x[:, c] ** 2).mean() * (y[:, c] ** 2).mean())
        correlation = covariance / np.sqrt(variance) if variance > 0 else None
        table.append(dict(
            class_name=name,
            correlation=None if correlation is None else float(correlation),
            correlation95=interval(boot_cor[:, c]),
            covariance=covariance, covariance95=interval(boot_cov[:, c]),
            binomial_variance=float(p[c] * (1 - p[c]) / 60),
        ))
    return table


def gate(summary):
    if not summary or not summary.get("contrasts"):
        return False
    negative = lambda x: x is not None and x < 0
    for key in ("C-A", "C-R", "C-S"):
        if not negative(summary["contrasts"][key]["high"]):
            return False
        if any(not negative(v[key]) for v in summary["omit_year"].values()):
            return False
        if not negative(summary["complete_60"]["contrasts"][key]):
            return False
        if not negative(summary["unknown"][key]):
            return False
    return True


def annual_report(blocks, fits):
    result = {}
    for year in sorted(fits):
        train, attempts = training_totals(blocks, year)
        theta = {arm: fits[year][arm].tolist() for arm in ARMS}
        result[year] = dict(training_blocks=train, training_attempts=attempts, theta=theta)
    return result


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for piece in iter(lambda: f.read(1 << 20), b""):
            h.update(piece)
    return h.hexdigest()


def evaluated(blocks):
    return [b for b in blocks if b.origin.year >= 2018 and not b.open]


def evaluation_years(blocks):
    return sorted({b.origin.year for b in evaluated(blocks)})


def fit_years(blocks, years):
    return {year: {arm: fit(blocks, year, arm) for arm in ARMS} for year in years}


def evaluate_n(blocks, *, donor=False):
    years = evaluation_years(blocks)
    fits = fit_years(blocks, years)
    test = evaluated(blocks)
    rows = score_blocks(test, fits)
    summary = summarize_rows(rows, donor_control(rows, test, fits) if donor else None)
    summary["annual"] = annual_report(blocks, fits)
    summary["cohorts"] = cohort_counts(blocks)
    return summary, rows, fits


def run():
    by_n = {n: [] for n in NS}
    archive_end = {}
    hashes = {}
    league_cohorts = defaultdict(dict)
    for league in LEAGUES:
        path = f"{league}_json.zip"
        matches = load(path)
        hashes[path] = sha256(path)
        blocks, end = league_blocks(matches, league)
        archive_end[league] = end.isoformat()
        for n in NS:
            subset = [b for b in blocks if b.n == n]
            by_n[n].extend(subset)
            league_cohorts[league][str(n)] = cohort_counts(subset)
    pooled = {}
    covariance60 = []
    for n in NS:
        blocks = ordered(by_n[n])
        summary, rows, _ = evaluate_n(blocks, donor=n == 60)
        summary["cohorts_by_league"] = {
            league: league_cohorts[league][str(n)] for league in LEAGUES
        }
        pooled[str(n)] = summary
        if n == 60:
            covariance60 = covariance_table(rows)
            blocks60 = blocks
    sensitivity = {}
    for league in LEAGUES:
        subset = ordered(b for b in blocks60 if b.league == league)
        fits = fit_years(subset, evaluation_years(subset))
        rows = score_blocks(evaluated(subset), fits)
        sensitivity[league] = summarize_rows(rows)
    return dict(
        classes=list(CLASSES), arms=list(ARMS),
        contrasts=[f"{a}-{b}" for a, b in CONTRASTS],
        archive_end=archive_end, pooled=pooled, league_only_60=sensitivity,
        covariance_complete_60=covariance60, passed=gate(pooled["60"]), sha256=hashes,
    )


def exact_array(a, b, label):
    if not np.array_equal(a, b):
        raise AssertionError(f"Truncation changed {label}")


def exact_scalar(a, b, label):
    if type(a) != type(b) or a != b:
        raise AssertionError(f"Truncation changed {label}")


def exact_landmark(original, rebuilt, label):
    for name in ("norms", "values", "z", "prefix_shares"):
        exact_array(getattr(original, name), getattr(rebuilt, name), f"{label} {name}")
    for name in ("r", "w", "origin", "match_end"):
        exact_scalar(getattr(original, name), getattr(rebuilt, name), f"{label} {name}")


def audit(years=None):
    archives = {league: load(f"{league}_json.zip") for league in LEAGUES}
    full = {league: league_blocks(matches, league)[0] for league, matches in archives.items()}
    primary = {league: [b for b in v if b.n == 60] for league, v in full.items()}
    primary_all = ordered(b for blocks in primary.values() for b in blocks)
    by_n = {n: ordered(b for blocks in full.values() for b in blocks if b.n == n) for n in NS}
    if years is None:
        years = sorted(set().union(*(evaluation_years(v) for v in by_n.values())))

    def end_truncated(year):
        day = date(year, 1, 1)
        return {
            league: league_blocks([
                (mid, m) for mid, m in archives[league]
                if date.fromisoformat(m["info"]["dates"][-1]) < day
            ], league)[0]
            for league in LEAGUES
        }

    theta_checks = landmark_checks = target_checks = presence_checks = 0
    start_checks = forecast_checks = mutation_theta_checks = mutation_prediction_checks = 0
    full_theta60 = {}
    truncated_theta60 = {}
    for year in years:
        day = date(year, 1, 1)
        truncated = []
        for league, league_truncated in end_truncated(year).items():
            truncated.extend(league_truncated)
            full60 = {b.player: b for b in primary[league]}
            truncated60 = {b.player: b for b in league_truncated if b.n == 60}
            for player, rebuilt in truncated60.items():
                if player not in full60:
                    raise AssertionError(f"Truncation added landmark {league} {player}")
                original = full60[player]
                exact_landmark(original, rebuilt, f"{year} {league} {player}")
                landmark_checks += 1
                presence_checks += 1
                if rebuilt.deadline < day:
                    for name in ("target_phase", "target_class", "target_runs"):
                        exact_array(
                            getattr(original, name), getattr(rebuilt, name),
                            f"{year} {league} {player} {name}",
                        )
                    target_checks += 1
            for player, original in full60.items():
                if original.match_end is None:
                    raise AssertionError(f"Missing landmark end {league} {player}")
                if original.match_end < day:
                    presence_checks += 1
                    if player not in truncated60:
                        raise AssertionError(f"Truncation lost landmark {league} {player}")
        truncated = ordered(truncated)
        for n in NS:
            before_blocks = by_n[n]
            after_blocks = [b for b in truncated if b.n == n]
            for arm in ARMS:
                before = fit(before_blocks, year, arm)
                after = fit(after_blocks, year, arm)
                exact_array(before, after, f"theta {year} {n} {arm}")
                if n == 60:
                    full_theta60.setdefault(year, {})[arm] = before
                    truncated_theta60.setdefault(year, {})[arm] = after
                theta_checks += 1
    for league in LEAGUES:
        eligible = ordered(evaluated(primary[league]))
        if not eligible:
            continue
        picks = [round(i * (len(eligible) - 1) / 9) for i in range(10)]
        for pick in picks:
            original = eligible[pick]
            keep = [
                (mid, m) for mid, m in archives[league]
                if date.fromisoformat(m["info"]["dates"][0]) <= original.origin
            ]
            blocks, _ = league_blocks(keep, league)
            found = [b for b in blocks if b.n == 60 and b.player == original.player]
            if len(found) != 1:
                raise AssertionError(f"Truncation lost landmark {league} {original.player}")
            rebuilt = found[0]
            exact_landmark(original, rebuilt, f"start {league} {original.player}")
            start_checks += 1
            year = original.origin.year
            theta = truncated_theta60.get(year)
            if theta is None:
                pool = [
                    b for blocks in end_truncated(year).values()
                    for b in blocks if b.n == 60
                ]
                theta = {arm: fit(pool, year, arm) for arm in ARMS}
                truncated_theta60[year] = theta
            for arm in ARMS:
                exact_array(
                    predict(arm, original, theta[arm]), predict(arm, rebuilt, theta[arm]),
                    f"forecast {league} {original.player} {arm}",
                )
                forecast_checks += 1
    for year in evaluation_years(primary_all):
        day = date(year, 1, 1)
        theta = full_theta60.get(year)
        if theta is None:
            theta = {arm: fit(primary_all, year, arm) for arm in ARMS}
        mutated = [
            replace(
                b, target_class=(b.target_class + 1) % 7,
                target_runs=b.target_runs + 1.0,
            ) if b.deadline >= day else b
            for b in primary_all
        ]
        mutated_theta = {arm: fit(mutated, year, arm) for arm in ARMS}
        for arm in ARMS:
            exact_array(theta[arm], mutated_theta[arm], f"mutation theta {year} {arm}")
            mutation_theta_checks += 1
        for b, mutated_block in zip(primary_all, mutated, strict=True):
            if b.origin.year != year:
                continue
            for arm in ARMS:
                exact_array(
                    predict(arm, b, theta[arm]), predict(arm, mutated_block, mutated_theta[arm]),
                    f"mutation prediction {year} {b.league} {b.player} {arm}",
                )
                mutation_prediction_checks += 1
    for name, count in (
        ("end-date theta", theta_checks), ("end-date landmark", landmark_checks),
        ("end-date target", target_checks), ("landmark presence", presence_checks),
        ("start-date landmark", start_checks), ("forecast", forecast_checks),
        ("mutation theta", mutation_theta_checks),
        ("mutation prediction", mutation_prediction_checks),
    ):
        print(f"{name} checks: {count}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", action="store_true")
    args = parser.parse_args()
    with threadpool_limits(1):
        if args.audit:
            audit()
            return
        report = run()
    Path("bowling-components.json").write_text(json.dumps(report, allow_nan=False, indent=2) + "\n")
    print(report["passed"])


if __name__ == "__main__":
    main()
