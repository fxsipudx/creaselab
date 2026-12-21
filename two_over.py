"""IPL two-over study: compile dated laws without observed continuation inputs."""

import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from zlib import crc32

import numpy as np
from scipy.special import softmax
from threadpoolctl import threadpool_limits

import captain_context as captain
import over_data
from cricket import load
from delivery_study import fitted
from distribution_study import DistributionHistory, run_crps
from over_dependence import attempts, fit_strength
from over_kernel import kernel, propagate
from over_scenarios import Prefix, panel
from over_study import fit_choice
from replay_clock import chronological
from two_over_kernel import context_index, event_table, simulate
from two_over_panel import label, window
from verify_tactics import identified


def fit_year(rows, decisions, year, strengths=None):
    train = [r for r in rows if int(r[2][:4]) < year]
    table = event_table(*kernel(Counter(e for r in train for _, e in r[-1])))
    x, y, path, offsets, _ = attempts(train)
    design = np.column_stack((x, path[:, :6]))
    scale, model = fitted(design, slice(None), y)
    if strengths is not None:
        q = (
            model.predict_proba(scale.transform(design))
            * table[2][path[:, 5].astype(int)]
        )
        q /= q.sum(axis=1, keepdims=True)
        strengths[year] = fit_strength(q, y, offsets)
    coef = model.coef_.T / scale.scale_[:, None]
    intercept = model.intercept_ - scale.mean_ @ coef
    choices = [r for r in decisions if r[0] < year]
    sizes = np.array([len(r[4]) for r in choices])
    starts = sizes.cumsum() - sizes
    xs = np.vstack([r[4][:, :24] for r in choices])
    scaler, beta = fit_choice(xs, starts, starts + np.array([r[5] for r in choices]))
    return table, coef, intercept, beta / scaler.scale_


def selection(s, p, history, spells, live, beta):
    """Compile 4 survivor masks x 16 contextual flags, including OTHER."""
    n = s.n + 1
    updated = {k: v[:] for k, v in spells.items()}
    updated.setdefault(p, []).append(s.n)
    roles = {q: captain.role(history, q) for q in updated}
    caps = {q: (4 - len(used)) * roles[q][2] for q, used in updated.items()}
    pool = sum(caps.values())
    logits = []
    for mask in range(4):
        pair = [v for i, v in enumerate(s.pair) if mask & (1 << i)]
        options, _, x = over_data.snapshot(
            n, s.target, s.score, s.w, pair, s.faced, updated, {p}, live, history
        )
        extra = np.zeros((len(options), 7))
        for j, q in enumerate(options[:-1]):
            e, m, d = roles[q]
            extra[j] = [
                e,
                e,
                e + m,
                e + m,
                d * (pool - caps[q]),
                d * (n - 1 - updated[q][-1]),
                d * (len(updated[q]) == 3),
            ]
        flags = (np.arange(16)[:, None] >> np.arange(4)) & 1
        logits.append(
            x @ beta[:17]
            + extra[:, 4:] @ beta[21:]
            + (flags * beta[17:21]) @ extra[:, :4].T
        )
    probs = softmax(np.vstack(logits), axis=1)
    fixed = context_index(
        0,
        1,
        s.faced[s.pair[0]],
        s.faced[s.pair[1]],
        False,
        s.last_runs,
        s.last_falls,
        s.score - s.last_runs,
        s.w - s.last_falls,
        s.n,
    )
    return options, probs, probs[fixed]


def compile_window(s, p, h, history, spells, live, fit):
    table, coef, bias, beta = fit
    options, probs, fixed = selection(s, p, history, spells, live, beta)
    actors, opening, need, _, n = h.features(s, p)
    first = actors @ coef[:-6] + bias
    band = over_data.phase(n + 1)
    bat = np.vstack([h.vector(0, q, band) for q in s.pair] + [np.zeros(8)]) @ coef[7:15]
    bowl = (
        np.stack([h.vector(1, q, band) if q else np.zeros(10) for q in options])
        @ coef[15:25]
    )
    limit = 12 * table[0][:, 1].max() + 1
    w, r = np.indices((10 - s.w, limit))
    need2 = np.maximum(0, need - r)
    rate = need2 / (19 - n)
    wickets = s.w + w
    death = int(n + 1 >= 15)
    bucket = 8 * death + 4 * (wickets >= 4)
    if need:
        bucket += 1 + (rate >= 8) + (rate >= 12)
    second = (
        bias
        + (n + 1) * coef[0]
        + death * coef[1]
        + int(need > 0) * coef[2]
        + coef[32 + bucket]
    )
    for j, v in (
        (3, wickets),
        (4, wickets**2),
        (5, (s.score + r) / (n + 1)),
        (25, need2),
        (26, rate),
        (27, np.minimum(12, need2)),
        (28, r),
        (29, w),
        (30, wickets * rate),
        (31, wickets * death),
    ):
        second += v[:, :, None] * coef[j]
    frozen = copy(s)
    frozen.n += 1
    neutral = h.features(frozen, p)[0][2].copy()
    neutral[15:25] = 0
    second = np.concatenate(
        (
            second,
            np.broadcast_to(neutral @ coef[:-6] + bias, (len(second), 1, len(bias))),
        ),
        axis=1,
    )
    state = (n, s.score, s.w, need, opening, *(int(s.faced[q]) for q in s.pair))
    return options, (
        table,
        coef[-6:].T.copy(),
        first,
        second,
        bat,
        bowl,
        coef[6],
        probs,
        fixed,
        state,
    )


def designs(matches, focus=False, strengths=None, hazard_fits=None):
    h = DistributionHistory()
    rows = list(panel(matches, h, extension=h))
    decisions = list(captain.panel(matches, SimpleNamespace(hands={}, styles={})))
    h = DistributionHistory()
    hist = over_data.History()

    def release(m):
        h.update(m)
        hist.update(m)

    year_fit = {}
    chase_checked = False
    for mid, m in chronological(matches, release):
        h.prepare(m)
        info = m["info"]
        year = int(info["dates"][0][:4])
        if year != int(info["dates"][-1][:4]):
            raise ValueError("Cross-year completion")
        if (
            info["overs"] != 20
            or info["balls_per_over"] != 6
            or info["outcome"].get("method")
            or len(m["innings"]) < 2
            or m["innings"][1].get("target", {}).get("overs") != 20
        ):
            continue
        ids = info["registry"]["people"]
        for inn_no, inn in enumerate(m["innings"][:2], 1):
            if inn.get("super_over") or inn.get("penalty_runs"):
                continue
            s = Prefix(inn.get("target", {}).get("runs"))
            live = defaultdict(lambda: np.zeros(3))
            spells = defaultdict(list)
            for n, o in enumerate(inn["overs"][:19]):
                if o["over"] != n or not o["deliveries"]:
                    break
                p = ids[o["deliveries"][0]["bowler"]]
                win = window((mid, inn_no), s, p, h)
                if win:
                    features = [
                        n,
                        s.w,
                        s.score / n,
                        s.last_runs,
                        s.last_falls,
                        win.need or 0,
                        (win.need or 0) / (20 - n),
                    ]
                    target = label(win, inn["overs"][n:], ids)
                    final = win.key == ("1136620", 1, 9)
                    if focus and not (
                        final
                        or (
                            not chase_checked
                            and year == 2018
                            and n == 18
                            and inn_no == 2
                            and win.supported
                        )
                    ):
                        pass
                    elif win.supported and 2018 <= year <= 2026:
                        if year not in year_fit:
                            year_fit[year] = fit_year(rows, decisions, year, strengths)
                            if hazard_fits is not None:
                                table, coef, bias, beta = year_fit[year]
                                slope, intercept = hazard_fits[year]
                                year_fit[year] = (
                                    table,
                                    np.column_stack((coef, slope)),
                                    np.r_[bias, intercept],
                                    beta,
                                )
                        alternatives = [p]
                        if final and not focus:
                            alternatives += [
                                q
                                for q in spells
                                if q != p and q not in s.last and s.used[q] < 4
                            ]
                        for starter in alternatives:
                            opts, args = compile_window(
                                s, starter, h, hist, spells, live, year_fit[year]
                            )
                            name = next(k for k, v in ids.items() if v == starter)
                            yield year, win, features, target, (
                                opts,
                                args,
                                name,
                                starter == p,
                            )
                        if inn_no == 2:
                            chase_checked = True
                        if focus and final and chase_checked:
                            return
                    elif not focus:
                        yield year, win, features, target, None
                balls = [identified(b, ids) for b in o["deliveries"]]
                try:
                    s.observe(balls)
                except ValueError:
                    break
                for q in s.last:
                    spells[q].append(n)
                for b in balls:
                    live[b["bowler"]] += (1, *over_data.charge(b))


def draw(args, seed, size):
    u = np.random.default_rng(seed).random((size, 27))
    return simulate(u, *args)


def normalized(x):
    return x / x.sum(axis=(-2, -1), keepdims=True)


def check(matches):
    for _, win, _, _, (_, args, _, _) in designs(matches, True):
        table, slopes, first, *_, state = args
        n, _, lost, need, opening, _, _ = state
        pmf, _, omitted = propagate(
            first, *table[:2], opening, need, 10 - lost, slopes, 6 * (20 - n)
        )
        reference = (pmf.sum(axis=1) / (1 - omitted)).cumsum()
        results = []
        for seed in (42, 89):
            hist, one, picks = draw(args, seed, 131072)
            cdf = normalized(one.sum(axis=0)).sum(axis=1).cumsum()
            error = abs(cdf[: len(reference)] - reference).max()
            assert error <= 0.01
            joint = normalized(hist.sum(axis=0))
            selection = picks.sum(axis=0)
            results.append(
                np.r_[
                    joint.sum(axis=2).cumsum(axis=1).ravel(),
                    joint[:, 25:].sum(axis=(1, 2)),
                    joint[:, :, 2:].sum(axis=(1, 2)),
                    (selection / selection.sum(axis=1, keepdims=True)).ravel(),
                ]
            )
        discrepancy = abs(results[0] - results[1]).max()
        print(win.key, error, discrepancy, flush=True)
        assert discrepancy <= 0.01


def neighbors(records):
    ordered = sorted(records)
    x = np.array([v for _, v, _, _ in ordered], float)
    sd = x.std(axis=0)
    sd[sd == 0] = 1
    return x, sd, np.array([(r, w) for _, _, r, w in ordered])


def direct(reference, features, shape):
    x, sd, labels = reference
    d = ((x - features) / sd) ** 2
    best = np.argsort(d.sum(axis=1), kind="stable")[:200]
    out = np.zeros(shape)
    np.add.at(out, tuple(labels[best].T), 1 / len(best))
    return out


def metrics(joint, y):
    pmf = joint.sum(axis=-1)
    runs = np.arange(pmf.shape[-1])
    crps = run_crps(pmf, y.runs)
    high = pmf[..., 25:].sum(axis=-1)
    multi = joint[..., 2:].sum(axis=(-2, -1))
    multi_loss = -np.log(
        np.clip(multi if y.wickets >= 2 else 1 - multi, 1e-12, 1 - 1e-12)
    )
    quiet = pmf[..., :9].sum(axis=-1)
    wicket = 1 - joint[..., 0].sum(axis=-1)
    mean = pmf @ runs
    return np.stack(
        (
            crps,
            (high - int(y.runs >= 25)) ** 2,
            multi_loss,
            (mean - y.runs) ** 2,
            (quiet - int(y.runs <= 8)) ** 2,
            (wicket - int(y.wickets > 0)) ** 2,
            high,
            quiet,
            wicket,
            multi,
            mean,
        ),
        axis=-1,
    )


def evaluate(row, ref):
    year, win, features, y, (opts, args, name, observed) = row
    start = perf_counter()
    hist, _, picks = draw(args, crc32(repr(win.key).encode()), 8192)
    elapsed = 1000 * (perf_counter() - start)
    counts = hist.sum(axis=0)
    rejected = 1 - counts.sum(axis=(1, 2)) / 8192
    direct_pmf = direct(ref, features, counts.shape[1:])
    pmfs = normalized(np.concatenate((counts[None], hist)))
    combined = np.concatenate(
        (np.broadcast_to(direct_pmf, (3, 1, *direct_pmf.shape)), pmfs), axis=1
    )
    result = metrics(combined, y)
    loss = None
    if y.second is not None:
        probs = picks.sum(axis=0)
        if not probs.sum():
            raise ValueError(("No sampled continuation", win.key))
        probs /= probs.sum(axis=1, keepdims=True)
        j = opts.index(y.second) if y.second in opts else -1
        loss = np.r_[-np.log(probs[:, j].clip(1e-12)), probs[:, -1], float(j == -1)]
    return year, win, y, name, observed, result, rejected, elapsed, loss


def summarize(records):
    games = defaultdict(list)
    for key, v in records:
        games[key].append(v)
    scores = np.stack([np.mean(v, axis=0) for v in games.values()])
    delta = scores[:, :, [4, 4, 2, 3, 4], :3] - scores[:, :, [0, 1, 1, 2, 3], :3]
    draws = (
        captain.bootstrap(games) @ delta[:, 0].reshape(len(scores), -1) / len(scores)
    )
    lo, hi = np.quantile(draws, [0.025, 0.975], axis=0).reshape(2, 5, 3)
    return dict(
        matches=len(scores),
        windows=len(records),
        scores=scores[:, 0, :, :6].mean(axis=0).tolist(),
        change=delta.mean(axis=0).tolist(),
        low=lo.tolist(),
        high=hi.tolist(),
        passed=bool((hi[:2] < 0).all() and (delta.mean(axis=0)[1:, :2] < 0).all()),
    )


def replay(matches):
    archive = defaultdict(list)
    current = []
    cached = {}
    keys = set()
    groups = defaultdict(list)
    calibration = defaultdict(list)
    choice = defaultdict(list)
    timings = []
    overflow = []
    final = {}

    def collect(job):
        year, w, y, name, observed, values, lost, elapsed, loss = job.result()
        if w.key == ("1136620", 1, 9):
            final[name] = values[0, 4, 6:].tolist()
        if not observed:
            return
        if w.key in keys or not np.isfinite(values).all():
            raise ValueError(w.key)
        keys.add(w.key)
        key = ("ipl", year, w.key[0])
        for g in ("all", "chase" if w.need else "first"):
            groups[g].append((key, values))
            calibration[g].append(np.r_[values[0, :, 6], float(y.runs >= 25)])
        if loss is not None:
            choice[key].append(loss)
        timings.append(elapsed)
        overflow.append(lost)

    last = None
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row in designs(matches):
            year, w, x, y, model = row
            if last != year:
                for i, entry in current:
                    archive[i].append(entry)
                current = []
                cached = {}
                last = year
                print(year, len(keys), flush=True)
            i = w.key[1]
            if model is None or model[-1]:
                current.append((i, (w.key, x, y.runs, y.wickets)))
            if model is None:
                continue
            if i not in cached:
                cached[i] = neighbors(archive[i])
            if not keys and not timings:
                jobs = []
                collect(pool.submit(evaluate, row, cached[i]))
            else:
                jobs.append(pool.submit(evaluate, row, cached[i]))
                if len(jobs) >= 16:
                    collect(jobs.pop(0))
        for job in jobs:
            collect(job)
    if len(keys) != 11000 or sum(map(len, choice.values())) != 10862:
        raise ValueError("Different study population")
    result = {k: summarize(rows) for k, rows in groups.items()}
    selection = np.stack([np.mean(v, axis=0) for v in choice.values()])
    draws = (
        captain.bootstrap(choice) @ (selection[:, 1] - selection[:, 0]) / len(selection)
    )
    result.update(
        calibration={k: np.mean(v, axis=0).tolist() for k, v in calibration.items()},
        selection=selection.mean(axis=0).tolist(),
        selection_interval=np.quantile(draws, [0.025, 0.975]).tolist(),
        ms=np.quantile(timings[1:], [0.5, 0.95]).tolist(),
        max_rejected=np.max(overflow, axis=0).tolist(),
        mean_rejected=np.mean(overflow, axis=0).tolist(),
        final=final,
    )
    return result


if __name__ == "__main__":
    with threadpool_limits(1):
        data = load("ipl_json.zip")
        check(data)
        report = replay(data)
    Path("two-over.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(report["all"])
