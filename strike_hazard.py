"""Research-only IPL catch transitions and independently fitted dismissal odds."""

import json
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zlib import crc32

import numpy as np
from scipy.special import logit
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from delivery_study import fitted
from hazard_calibration import adjusted, shifted_table, since_wicket
from over_kernel import event, kernel
from over_scenarios import Prefix
from post_wicket import WIDTHS, collect, probabilities, risk_sets
from state_occupancy import observed, tally
from two_over import designs, metrics
from two_over_kernel import event_table, simulate
from verify_tactics import identified


MERGED = (5, 0, 0, 0, 0, 1, 0)


def crossing(ball, following, final):
    if following is None:
        return None
    pair = {following["batter"], following["non_striker"]}
    if len(pair) != 2 or ball["non_striker"] not in pair or ball["batter"] in pair:
        return None
    return (following["batter"] == ball["non_striker"]) ^ final


def catch_counts(matches):
    """Mirror panel eligibility. Next-pair labels never enter the held-out year."""
    counts = defaultdict(Counter)
    for _, m in matches:
        info = m["info"]
        year = int(info["dates"][-1][:4])
        if (
            year >= 2022
            or info["overs"] != 20
            or info["balls_per_over"] != 6
            or info["outcome"].get("method")
            or len(m["innings"]) < 2
            or m["innings"][1].get("target", {}).get("overs") != 20
        ):
            continue
        ids = info["registry"]["people"]
        for inn in m["innings"][:2]:
            if inn.get("super_over") or inn.get("penalty_runs"):
                continue
            state = Prefix(inn.get("target", {}).get("runs"))
            overs = inn["overs"]
            for n, o in enumerate(overs[:20]):
                balls = o["deliveries"]
                if not balls or n != o["over"]:
                    break
                if n >= 6 and len(state.pair) == 2:
                    legal = 0
                    for i, b in enumerate(balls):
                        e = event(b)
                        legal += int(not e[3])
                        if e != MERGED:
                            continue
                        c = counts[year]
                        c["merged"] += 1
                        if b["wickets"][0]["kind"] != "caught":
                            continue
                        c["caught"] += 1
                        following = None
                        if i + 1 < len(balls) and legal < 6:
                            following = balls[i + 1]
                        elif (
                            i + 1 == len(balls)
                            and legal == 6
                            and n + 1 < len(overs)
                            and overs[n + 1]["over"] == n + 1
                            and overs[n + 1]["deliveries"]
                        ):
                            following = overs[n + 1]["deliveries"][0]
                        label = crossing(b, following, legal == 6)
                        if label is not None:
                            c["known"] += 1
                            c["crossed"] += int(label)
                try:
                    state.observe([identified(b, ids) for b in balls])
                except ValueError:
                    break
    return counts


def ipl_rule(year, counts):
    if year >= 2022:
        return dict(crossing=0.0, fraction=0.0)
    c = sum((v for k, v in counts.items() if k < year), Counter())
    if not c["known"]:
        raise ValueError("No prior IPL catch labels")
    rate = (c["crossed"] + 1) / (c["known"] + 2)
    return dict(c, crossing=rate, fraction=rate * c["caught"] / c["merged"])


def catch_brier(counts, rules):
    # Reversing the end changes both target and probability to their
    # complements on ball six, leaving squared error unchanged.
    n = errors = adjusted_loss = 0
    for year in range(2018, 2022):
        c = counts[year]
        p = rules[year]["crossing"]
        n += c["known"]
        errors += c["crossed"]
        adjusted_loss += (
            c["crossed"] * (1 - p) ** 2 + (c["known"] - c["crossed"]) * p**2
        )
    return dict(n=n, original=errors / n, corrected=adjusted_loss / n)


def catch_table(table, fraction):
    if not fraction:
        return table
    events, weights = table[:2]
    (j,) = np.flatnonzero((events == MERGED).all(axis=1))
    # Adjacent subintervals keep all unrelated uniform draws unchanged.
    changed = np.insert(events, j + 1, events[j], axis=0)
    changed[j + 1, 4] = 1
    mass = np.insert(weights, j + 1, weights[j] * fraction)
    mass[j] *= 1 - fraction
    return event_table(changed, mass)


def summarize(games):
    n = np.array([v[0] for v in games.values()])
    scores = np.stack([v[1] for v in games.values()]) / n[:, None, None]
    draws = bootstrap(games).astype(float)
    result = dict(matches=len(n), n=int(n.sum()))
    # Original, rule-aware joint, calibrated and independent.
    delta = scores[:, [1, 3, 3], :3] - scores[:, [0, 1, 2], :3]
    for key, w in (("match", np.ones_like(n)), ("exposure", n)):
        samples = (draws @ (delta.reshape(len(n), -1) * w[:, None])) / (draws @ w)[
            :, None
        ]
        lo, hi = np.quantile(samples, [0.025, 0.975], axis=0).reshape(2, 3, 3)
        result[key] = dict(
            scores=np.average(scores, axis=0, weights=w).tolist(),
            change=np.average(delta, axis=0, weights=w).tolist(),
            low=lo.tolist(),
            high=hi.tolist(),
        )
    return result


def add(groups, name, key, v, weight=1):
    n, total = groups[name].get(key, (0, 0))
    groups[name][key] = n + weight, total + weight * v


def panels(year):
    return ("all", "old" if year < 2022 else "modern")


def deliveries(matches, controls, rules):
    risk, _ = risk_sets(matches)
    rows = list(collect(matches, risk, score_all=True))
    fits = {}
    groups = defaultdict(dict)
    for year in range(2018, 2027):
        train = [r for r in rows if r.year < year and r.train]
        test = [r for r in rows if r.year == year and r.announced]
        counts = Counter(r.outcome for r in train)
        if year < 2022 and counts[MERGED] != rules[year]["merged"]:
            raise ValueError("Catch population mismatch")
        x = np.stack([r.x[: -WIDTHS[-1]] for r in train])
        z = np.stack([r.x[: -WIDTHS[-1]] for r in test])
        labels = np.array([r.outcome for r in train])
        actual = np.array([r.outcome for r in test])
        scale, joint = fitted(x, slice(None), labels[:, 0])
        keep = x[:, -1] == 0
        binary = LogisticRegression(C=0.01, max_iter=300).fit(
            scale.transform(x[keep]), labels[keep, 5] != 0
        )
        slope = binary.coef_[0] / scale.scale_
        fits[year] = (slope, binary.intercept_[0] - scale.mean_ @ slope)
        np.testing.assert_allclose(
            z @ slope + fits[year][1],
            binary.decision_function(scale.transform(z)),
            atol=1e-10,
        )
        events, weights = kernel(counts)
        p = joint.predict_proba(scale.transform(z))
        free = z[:, -1].astype(int)
        _, q, _ = probabilities(p, free, events, weights)
        out = actual[:, 5] != 0
        shift = np.where(free, 0, z @ slope + fits[year][1] - logit(q))
        offsets = np.array(controls["coefs"][str(year)][1])[
            [int(bool(r.groups)) for r in test]
        ]
        values = []
        for a in (np.zeros(len(test)), offsets, shift):
            classes, h, mean = adjusted(p, free, events, weights, a)
            values.append(
                np.column_stack(
                    (
                        -np.log(np.where(out, h, 1 - h).clip(1e-12)),
                        -np.log(
                            classes[np.arange(len(test)), actual[:, 0]].clip(1e-12)
                        ),
                        (mean - actual[:, 1]) ** 2,
                        h,
                        out,
                    )
                )
            )
        for r, v in zip(test, np.stack([values[0], *values], axis=1), strict=True):
            key = "ipl", year, r.mid
            for g in panels(year):
                add(groups, g, key, v)
                if r.weight:
                    add(groups, "post_" + g, key, v, r.weight)
        print("fit", year, flush=True)
    result = {g: summarize(v) for g, v in groups.items()}
    for name, source in (("all", "all"), ("post_all", "post")):
        ref = controls["delivery"][source]
        if result[name]["n"] != ref["n"]:
            raise ValueError(name)
        np.testing.assert_allclose(
            np.array(result[name]["match"]["scores"])[[0, 2]],
            np.array(ref["scores"])[[0, 2], :5],
            atol=1e-9,
            rtol=0,
        )
    return fits, result


def forecast(key, args, rule, age, coefs):
    u = np.random.default_rng(crc32(repr(key).encode())).random((8192, 27))
    table = catch_table(args[0], rule["fraction"])
    joint = [
        a[:7] if i == 1 else a[..., :7] if 2 <= i <= 6 else a
        for i, a in enumerate(args)
    ]
    joint[0] = table

    def draw(params, recent=None):
        trace = np.empty((len(u), 3), dtype=np.int64)
        audit = np.empty((len(u), 26), dtype=np.int16)
        counts = simulate(u, *params, np.zeros((len(u), 2)), trace, recent, age, audit)[
            0
        ]
        total = counts.sum(axis=(0, 1))
        details = tally(trace, audit, len(params[-2]))[2]
        return total / total.sum(), details[3:5], 1 - total.sum() / len(u)

    original = draw([args[0], *joint[1:]])
    corrected = draw(joint) if rule["fraction"] else original
    calibrated = draw(
        [shifted_table(table, coefs[0]), *joint[1:]], shifted_table(table, coefs[1])
    )
    hazard = draw([table, *args[1:]])
    return [np.stack(v) for v in zip(original, corrected, calibrated, hazard)]


def rollout(matches, ref, controls, rules, fits):
    groups = defaultdict(dict)
    pending = deque()
    index = dict(matches)
    rejected = []

    def consume():
        year, w, y, actual, job = pending.popleft()
        pmfs, detail, dropped = job.result()
        rejected.append(dropped)
        v = np.column_stack(
            (
                metrics(pmfs, y),
                detail,
                np.tile(actual, (4, 1)),
                np.full(4, y.wickets >= 2),
            )
        )
        for g in panels(year):
            add(groups, g, ("ipl", year, w.key[0]), v)

    with ThreadPoolExecutor(max_workers=4) as pool:
        for year, w, _, y, model in designs(matches, hazard_fits=fits):
            if not model or not model[-1]:
                continue
            mid, i, n = w.key
            overs = index[mid]["innings"][i - 1]["overs"]
            actual = observed(w, y, overs[n:], model[0])[2][3:5]
            job = pool.submit(
                forecast,
                w.key,
                model[1],
                rules[year],
                since_wicket(overs, n),
                controls["coefs"][str(year)][1],
            )
            if not pending or pending[-1][0] != year:
                print("paths", year, flush=True)
            pending.append((year, w, y, actual, job))
            if len(pending) >= 16:
                consume()
        while pending:
            consume()
    result = {k: summarize(v) for k, v in groups.items()}
    if result["all"]["n"] != 11000:
        raise ValueError("Panel changed")
    np.testing.assert_allclose(
        result["all"]["match"]["scores"][0][:6],
        ref["all"]["scores"][4],
        atol=1e-9,
        rtol=0,
    )
    result["max_rejected"] = np.max(rejected, axis=0).tolist()
    return result


def passes(d, p):
    return all(
        d["post_all"][w]["high"][i][0] < 0
        and p["all"][w]["high"][i][2] < 0
        and max(d["all"][w]["change"][i]) <= 0
        and max(p["all"][w]["change"][i][:2]) <= 0
        for w in ("match", "exposure")
        for i in (1, 2)
    )


def run(matches, controls, ref):
    counts = catch_counts(matches)
    rules = {y: ipl_rule(y, counts) for y in range(2018, 2027)}
    fits, d = deliveries(matches, controls, rules)
    p = rollout(matches, ref, controls, rules, fits)
    return dict(
        rules=rules,
        catch_brier=catch_brier(counts, rules),
        delivery=d,
        paths=p,
        passed=passes(d, p),
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        result = run(
            load("ipl_json.zip"),
            json.loads(Path("hazard-calibration.json").read_bytes()),
            json.loads(Path("two-over.json").read_bytes()),
        )
    Path("strike-hazard.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    print(result["passed"])
