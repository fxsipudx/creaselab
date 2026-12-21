"""Retrospective IPL identity oracles. Not available to live forecasts."""

import json
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from deployment import CUTOFFS, fit, forecast, panel, path_draws, paths, weights
from deployment_runs import earlier
from feasible_reserve import phase_features, predict
from remaining_depth import collect


def next_only(row, beta, starter):
    """Force one starter, not the rest of the spell or any scoring events."""
    q = row.quota.copy()
    prev = row.previous.copy()
    names = row.names
    if starter in names:
        k = names.index(starter)
        if not q[k] or prev[k] == row.n:
            raise ValueError("Impossible next starter")
        q[k] -= 1
        prev[k] = row.n + 1
    else:
        names = names + (starter,)
    u, rng = path_draws(row)
    suffix = paths(q, prev, weights(row, beta)[1:], u[:, 1:], rng)[2]
    result = np.zeros((len(names), 2))
    result[names.index(starter), int(row.n >= 15)] = 1
    for j, col in enumerate(suffix.T, row.n + 1):
        result[:, int(j >= 15)] += np.bincount(col, minlength=len(names)) / len(u)
    return names, result


def complete(row, labels):
    if len(labels) != 20 - row.n:
        return None
    names = row.names + tuple(sorted(set(labels) - set(row.names)))
    result = np.zeros((len(names), 2))
    for j, p in enumerate(labels, row.n):
        result[names.index(p), int(j >= 15)] += 1
    return names, result


def assignments(matches, reference):
    training, tests, _ = panel(matches, first_test=2011)
    records = {}
    checked = set()
    audit = Counter()
    for year in sorted(tests):
        beta = fit(earlier(training, year))
        print(year, len(tests[year]), flush=True)
        for row, labels in tests[year]:
            key = row.mid, row.n
            if key in records or row.year != year:
                raise ValueError(key)
            p = forecast(row, beta)[0][0, 2:]
            if year >= 2018:
                name = f"{row.mid}:{row.n}"
                saved = reference[name]
                if tuple(saved["names"]) != row.names:
                    raise ValueError("Roster mismatch")
                np.testing.assert_array_equal(p[1], saved["probabilities"])
                checked.add(name)
                audit["no_next"] += int(not labels)
                audit["next_outside"] += int(
                    bool(labels) and labels[0] not in row.names
                )
                if len(labels) == 20 - row.n:
                    audit["full_outside"] += sum(x not in row.names for x in labels)
            controls = np.stack([p[:, :-5].sum(axis=1), p[:, -5:].sum(axis=1)], axis=2)
            records[key] = (
                row.names,
                controls,
                next_only(row, beta, labels[0]) if labels else None,
                complete(row, labels),
            )
    if checked != reference.keys():
        raise ValueError("Changed deployment forecast population")
    return records, audit


def build(matches, records):
    ids = {id(m): mid for mid, m in matches}

    def features(h, s, field):
        if h.year < 2011 or s.n not in CUTOFFS:
            return None
        roster, controls, first, full = records[ids[id(h.match)], s.n]
        if roster != tuple(sorted(field)):
            raise ValueError("Scoring roster changed")
        blocks = [phase_features(h, s, roster, controls)]
        for oracle in (first, full):
            if oracle is not None:
                names, counts = oracle
                np.testing.assert_allclose(counts.sum(axis=0), [15 - s.n, 5])
                blocks.append(phase_features(h, s, names, counts[None]))
        return np.vstack(blocks)

    rows, _, _ = collect(matches, features)
    panels = {k: defaultdict(list) for k in ("control", "next", "full")}
    seen = set()
    for r in rows:
        if r.year < 2011 or r.over not in CUTOFFS:
            continue
        key = r.mid, r.over
        if key in seen:
            raise ValueError(key)
        seen.add(key)
        x = r.blocks[-1]
        # The design width is fixed inside each fit, so survival cannot
        # enter the next-only model through the presence of the full oracle.
        for name, width in (("control", 2), ("next", 3), ("full", 4)):
            if len(x) >= width:
                panels[name][r.year].append(
                    replace(r, blocks=(r.blocks[0], (x[:width],)))
                )
    if seen != records.keys():
        raise ValueError("Unmatched scoring panel")
    return panels


def summary(games):
    n = np.array([len(g) for g in games.values()])
    x = np.stack([np.mean(g, axis=0) for g in games.values()])
    early = np.array([year < 2026 for _, year, _ in games])
    draws = bootstrap(games).astype(float)
    result = dict(matches=len(n), checkpoints=int(n.sum()))
    comparisons = {"next": x[:, 3:4] - x[:, :3]}
    if x.shape[1] == 5:
        comparisons["full"] = x[:, 4:5] - x[:, :4]
    for key, w in (("match", np.ones_like(n)), ("checkpoint", n)):
        stats = dict(rmse=np.sqrt(np.average(x, axis=0, weights=w)).tolist())
        for name, d in comparisons.items():
            low, high = np.quantile(
                (draws @ (d * w[:, None])) / (draws @ w)[:, None],
                [0.025, 0.975],
                axis=0,
            )
            stats[name] = dict(
                change=np.average(d, weights=w, axis=0).tolist(),
                low=low.tolist(),
                high=high.tolist(),
                without2026=np.average(d[early], weights=w[early], axis=0).tolist(),
            )
        result[key] = stats
    return result


def replay(seasons):
    groups = defaultdict(lambda: defaultdict(list))
    for year in range(2018, 2027):
        test = seasons[year]
        for r, p in zip(test, predict(earlier(seasons, year), test), strict=True):
            for group in ("all", str(r.over)):
                groups[group]["ipl", year, r.mid].append((p - r.outcome) ** 2)
    return groups


def run(matches, reference, prior):
    records, audit = assignments(matches, reference)
    panels = build(matches, records)
    for group, games in replay(panels["control"]).items():
        errors = np.stack([np.mean(v, axis=0) for v in games.values()])
        n = [len(v) for v in games.values()]
        if (
            sum(n) != prior[group]["checkpoints"]
            or len(games) != prior[group]["matches"]
        ):
            raise ValueError("Changed control panel")
        for key, w in (("match", None), ("checkpoint", n)):
            np.testing.assert_allclose(
                np.sqrt(np.average(errors, axis=0, weights=w)),
                np.array(prior[group][key]["rmse"])[[0, 3, 4]],
                atol=1e-9,
                rtol=0,
            )
    result = dict(audit=audit)
    for name in ("next", "full"):
        result[name] = {k: summary(v) for k, v in replay(panels[name]).items()}
        primary = result[name]["all"]["match"][name]
        result[name]["passed"] = (
            max(primary["high"][:3] + primary["without2026"][:3]) < 0
        )
    return result


if __name__ == "__main__":
    with threadpool_limits(1):
        report = run(
            load("ipl_json.zip"),
            json.loads(Path("deployment.json").read_bytes())["forecasts"],
            json.loads(Path("deployment-runs.json").read_bytes())["scores"],
        )
    Path("deployment-oracle.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n"
    )
    print(report["audit"], report["next"]["all"], report["full"]["all"])
