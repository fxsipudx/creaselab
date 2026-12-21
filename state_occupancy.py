"""Account for repeat dismissals using pre-attempt state visits per start."""

import json
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zlib import crc32

import numpy as np
from numba import njit
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from over_kernel import event
from two_over import designs, metrics
from two_over_kernel import simulate
from two_over_panel import windows


def strike_audit(matches):
    """Post-hoc: apply the existing end rule to actual first wickets only."""
    index = dict(matches)
    counts = defaultdict(Counter)
    for w, y, _ in windows(matches, Counter()):
        if not y.wickets:
            continue
        mid, i, n = w.key
        m = index[mid]
        season = m["info"]["dates"][0][:4]
        overs = m["innings"][i - 1]["overs"][n : n + 2]
        previous = None
        for over in overs:
            for b in over["deliveries"]:
                if previous:
                    survivor, expected, kind = previous
                    actual = b["batter"] != survivor
                    for group in (
                        "all",
                        "before2022" if season < "2022" else "since2022",
                    ):
                        counts[group].update(
                            attempts=1,
                            expected=int(expected),
                            actual=int(actual),
                            mismatches=int(expected != actual),
                            catches=int(kind == "caught"),
                            catch_errors=int(kind == "caught" and expected != actual),
                        )
                    break
                e = event(b)
                if e[5]:
                    survivor = b["non_striker" if e[5] == 1 else "batter"]
                    expected = (e[5] == 1) ^ bool(e[4]) ^ (b is over["deliveries"][-1])
                    previous = survivor, expected, b["wickets"][0]["kind"]
            else:
                continue
            break
    if counts["all"]["attempts"] != 5024:
        raise ValueError("Changed post-wicket opportunity count")
    return dict(counts)


@njit(nogil=True)
def tally(trace, audit, noptions):
    cells = np.zeros((12, 2, 3, 2))
    hits = np.zeros(12)
    choices = np.zeros(noptions)
    info = np.zeros(7)
    count = 0
    for i in range(len(trace)):
        pos, opening, total = trace[i]
        if total < 0:
            continue
        count += 1
        info[0] += int(opening == 0)
        info[1] += int(total == 0)
        if total == 0:
            continue
        hits[pos] += 1
        info[2] += audit[i, 24]
        if opening == 1 and audit[i, 25] >= 0:
            choices[audit[i, 25]] += 1
        first = True
        for j in range(24):
            code = audit[i, j]
            if code < 0:
                continue
            t, role, pressure = code // 12, (code // 6) % 2, (code // 2) % 3
            cells[t, role, pressure, 0] += 1
            cells[t, role, pressure, 1] += code % 2
            if first:
                info[3] += 1
                info[4] += role
                info[5] += int(pressure > 0)
                info[6] += int(pressure == 2)
                first = False
    return cells / count, hits / count, info / count, choices / count


def observed(w, y, overs, options):
    cells = np.zeros((12, 2, 3, 2))
    hits = np.zeros(12)
    info = np.zeros(7)
    choices = np.zeros(len(options))
    info[:2] = [y.first_over_falls == 0, y.wickets == 0]
    if y.first_over_falls == 1 and y.second is not None:
        choices[options.index(y.second) if y.second in options else -1] = 1
    survivor = None
    legal = runs = 0
    for over in overs[:2]:
        for b in over["deliveries"]:
            e = event(b)
            out = bool(e[5])
            if survivor is not None:
                incoming = int(b["batter"] != survivor)
                balls = 6 * (20 - w.key[2]) - legal
                pressure = 0 if w.need is None else 1 + int(w.need - runs >= 2 * balls)
                cells[legal, incoming, pressure] += [1, int(out)]
                if not info[3]:
                    info[3:] = [1, incoming, pressure > 0, pressure == 2]
                if out:
                    return cells, hits, info, choices
            elif out:
                hits[legal] = 1
                info[2] = 12 - legal - int(not e[3])
                survivor = b["non_striker" if e[5] == 1 else "batter"]
            legal += int(not e[3])
            runs += e[1]
            if legal == 12 or (w.need and runs >= w.need) or (out and w.left == 1):
                return cells, hits, info, choices
    return cells, hits, info, choices


def forecast(key, args):
    u = np.random.default_rng(crc32(repr(key).encode())).random((8192, 27))
    trace = np.empty((len(u), 3), dtype=np.int64)
    audit = np.empty((len(u), 26), dtype=np.int16)
    hist = simulate(u, *args, np.zeros((len(u), 2)), trace, audit=audit)[0].sum(
        axis=(0, 1)
    )
    joint = hist / hist.sum()
    n = len(args[-2])
    full = tally(trace, audit, n)
    np.testing.assert_allclose(
        full[0][..., 1].sum(), joint[:, 2:].sum(), atol=1e-12, rtol=0
    )
    halves = [tally(trace[i : i + 4096], audit[i : i + 4096], n)[0] for i in (0, 4096)]
    return joint, full, halves


def split(cells, band=3):
    """Input ends in source, legal position, role, pressure, count/event."""
    x = cells.reshape(*cells.shape[:-4], 12 // band, band, 2, 3, 2).sum(axis=-4)
    x = x.reshape(*cells.shape[:-5], 2, -1, 2)
    m = x[..., 0]
    y = x[..., 1]
    h = np.divide(y, m, out=np.zeros_like(y), where=m > 0)
    common = (m > 0).all(axis=-2)

    def diff(a):
        return a[..., 0, :] - a[..., 1, :]

    exposure = (common * diff(m) * h.mean(axis=-2)).sum(axis=-1)
    hazard = (common * diff(h) * m.mean(axis=-2)).sum(axis=-1)
    residual = (~common * diff(y)).sum(axis=-1)
    gap = diff(y).sum(axis=-1)
    np.testing.assert_allclose(gap, exposure + hazard + residual, atol=1e-12, rtol=0)
    return np.stack(
        (
            gap,
            exposure,
            hazard,
            residual,
            hazard - exposure,
            (~common * m[..., 0, :]).sum(axis=-1),
            (~common * m[..., 1, :]).sum(axis=-1),
        ),
        axis=-1,
    )


def summarize(games, ref=None, previous=None):
    n = np.array([len(v) for v in games.values()])
    scores = np.mean(
        [np.mean([r[0] for r in g], axis=0) for g in games.values()], axis=0
    )
    if ref is not None:
        np.testing.assert_allclose(scores, ref["scores"][4], atol=1e-9, rtol=0)
    totals = np.stack([np.sum([r[1] for r in g], axis=0) for g in games.values()])
    cells = totals.sum(axis=0) / n.sum()
    details = np.sum([r[2] for g in games.values() for r in g], axis=0)
    hits = details[:, :12]
    info = details[:, 12:]
    if previous is not None:
        np.testing.assert_allclose(
            hits.sum(axis=1) / n.sum(), previous["any"], rtol=0, atol=1e-9
        )
        np.testing.assert_allclose(
            cells[:2, ..., 1].sum(axis=(1, 2, 3)),
            previous["multiple"],
            rtol=0,
            atol=1e-9,
        )
    weights = bootstrap(games).astype(float)
    draws = (weights @ totals[:, :2].reshape(len(n), -1)) / (weights @ n)[:, None]
    draws = draws.reshape(-1, 2, 12, 2, 3, 2)
    result = {}
    for band in (3, 1):
        lo, hi = np.quantile(split(draws, band), [0.025, 0.975], axis=0)
        result[str(band)] = dict(
            point=split(cells[:2], band).tolist(),
            low=lo.tolist(),
            high=hi.tolist(),
            halves=[split(cells[[i, 1]], band).tolist() for i in (2, 3)],
        )
    result.update(
        windows=int(n.sum()),
        matches=len(n),
        hits=hits.tolist(),
        details=info.tolist(),
        cells=cells[:2].tolist(),
    )
    return result


def run(matches, ref, prior):
    index = dict(matches)
    groups = defaultdict(lambda: defaultdict(list))
    pending = deque()
    keys = set()

    def consume():
        year, w, y, options, job = pending.popleft()
        mid, i, n = w.key
        joint, sim, halves = job.result()
        actual = observed(w, y, index[mid]["innings"][i - 1]["overs"][n:], options)
        if actual[0][..., 1].sum() != int(y.wickets >= 2):
            raise ValueError(w.key)
        # Pick the leader using only simulated paths reaching the decision
        # with exactly one dismissal. Compare the same candidate in history.
        leader = sim[3].argmax()
        if not sim[3].sum() and actual[3].sum():
            raise ValueError(("No decision paths", w.key))
        detail = np.stack(
            [np.r_[h, d, b.sum(), b[-1], b[leader]] for _, h, d, b in (sim, actual)]
        )
        row = metrics(joint, y)[:6], np.stack([sim[0], actual[0], *halves]), detail
        for g in ("all", "first" if w.need is None else "chase"):
            groups[g]["ipl", year, mid].append(row)

    with ThreadPoolExecutor(max_workers=4) as pool:
        for year, w, _, y, model in designs(matches):
            if not model or not model[-1]:
                continue
            if w.key in keys or y.miscount:
                raise ValueError(w.key)
            keys.add(w.key)
            if not pending or pending[-1][0] != year:
                print(year, len(keys), flush=True)
            pending.append(
                (year, w, y, model[0], pool.submit(forecast, w.key, model[1]))
            )
            if len(pending) >= 16:
                consume()
        while pending:
            consume()
    report = {g: summarize(v, ref[g], prior[g]["point"]) for g, v in groups.items()}
    all_rows = report["all"]
    np.testing.assert_allclose(
        [
            all_rows["windows"],
            sum(all_rows["hits"][1]),
            all_rows["details"][1][3],
            *np.array(all_rows["cells"][1]).sum(axis=(0, 1, 2)) * len(keys),
        ],
        [11000, 5325, 5024, 28572, 1358],
        rtol=0,
        atol=1e-7,
    )
    for label, modern in (("before2022", False), ("since2022", True)):
        report[label] = summarize(
            {k: v for k, v in groups["all"].items() if (k[1] >= 2022) == modern}
        )
    report["strike_audit"] = strike_audit(matches)
    return report


if __name__ == "__main__":
    with threadpool_limits(1):
        report = run(
            load("ipl_json.zip"),
            json.loads(Path("two-over.json").read_bytes()),
            json.loads(Path("repeat-wickets.json").read_bytes()),
        )
    Path("state-occupancy.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n"
    )
    print(report["all"]["3"])
