"""Post-toss experiment. All lineups and bowling plans precede the first ball."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from numba import njit

from chase import Chase, cell, chase_tables, diagnostic
from cricket import fixture, team
from eras import FILES, Pool, events, normalize, regime
from metrics import evaluate


def bowling_plan(work):
    # Four rounds of five different bowlers guarantee the four-over cap.
    selected = np.argsort(-work.sum(axis=1), kind="stable")[:5].tolist()
    plan = []
    for over in range(20):
        if over % 5 == 0:
            available = selected.copy()
        phase = 0 if over < 6 else 1 if over < 15 else 2
        eligible = [p for p in available if not plan or p != plan[-1]]
        choice = max(eligible, key=lambda p: work[p, phase])
        plan.append(choice)
        available.remove(choice)
    return plan


def tables(base, squads, first, second, impact):
    cdf = np.empty((2, 20, 11, 9))
    for inn, (bat, bowl) in enumerate(((first, second), (second, first))):
        bat_ratios, bat_work = squads[bat]
        bowl_ratios, bowl_work = squads[bowl]
        batting = bat_ratios[:, 0].copy()
        bowling = bowl_ratios[:, 1].copy()
        usage = bat_work[:, 0] @ [3, 2, 1]
        order = np.argsort(-usage, kind="stable")
        plan = bowling_plan(bowl_work[:, 1])
        if impact and inn == 1:
            # Neutral replacement proxies; never inspect actual substitution choices.
            order = np.insert(order[:-1], 5, order[-1])
            batting[order[5]] = 1
            bowling[min(set(plan), key=lambda i: (bowl_work[i, 1].sum(), i))] = 1
        for over, bowler in enumerate(plan):
            phase = 0 if over < 6 else 1 if over < 15 else 2
            weights = base[inn, phase] * batting[order, phase] * bowling[bowler, phase]
            cdf[inn, over] = normalize(weights).cumsum(axis=1)
    return cdf


@njit(cache=True)
def play(cdf, draws, seed, pressure=None, first_scores=None):
    np.random.seed(seed)
    scores = np.zeros((draws, 2), dtype=np.int32)
    wickets = np.zeros((draws, 2), dtype=np.int32)
    for game in range(draws):
        for inn in range(2):
            if inn == 0 and first_scores is not None:
                scores[game, 0] = first_scores[game]
                continue
            striker, other, legal, runs, lost = 0, 1, 0, 0, 0
            while legal < 120 and lost < 10 and (inn == 0 or runs <= scores[game, 0]):
                u = np.random.random()
                event = 0
                if pressure is not None and inn == 1:
                    _, k, r = cell(legal, scores[game, 0] + 1 - runs, lost)
                    distribution = pressure[legal // 6, striker, k, r]
                else:
                    distribution = cdf[inn, legal // 6, striker]
                while event < 8 and u > distribution[event]:
                    event += 1
                if event == 8:
                    runs += 1
                    continue
                if event == 7:
                    lost += 1
                    striker = lost + 1
                else:
                    runs += event
                    if event % 2:
                        striker, other = other, striker
                legal += 1
                if legal % 6 == 0:
                    striker, other = other, striker
            scores[game, inn] = runs
            wickets[game, inn] = lost
    return scores, wickets


def forecast(pool, f, draws, rates=None):
    a, b = f["teams"]
    if (a == b or f["decision"] not in ("bat", "field") or f["toss"] not in (a, b)
            or any(len(f["xi"][t]) != 11 for t in (a, b))
            or len(set(f["xi"][a] + f["xi"][b])) != 22 or draws < 1):
        raise ValueError("Invalid post-toss fixture or draw count")
    first, second = (a, b) if (f["toss"] == a) == (f["decision"] == "bat") else (b, a)
    seed = int(hashlib.sha256((f["date"] + first + second).encode()).hexdigest()[:8], 16)
    report = {"date": f["date"], "teams": [a, b], "first": first, "through": pool.through,
              "period": regime(f["date"]), "draws": draws, "probs": {"coin": .5}, "innings": {}}
    for name, rules, cross in (("pooled", False, False), ("era", True, False),
                               ("transfer", True, True)):
        base, squads = pool.distributions(f, rules, cross)
        cdf = tables(base, squads, first, second, rules and report["period"] >= 2023)
        scores, wickets = play(cdf, draws, seed)
        margin = scores[:, 0] - scores[:, 1]
        p = (np.sum(margin > 0) + .5*np.sum(margin == 0) + .5) / (draws + 1)
        report["probs"][name] = p if first == a else 1-p
        report["innings"][name] = dict(mean=scores[:, 0].mean(),
                                        interval90=np.quantile(scores[:, 0], [.05, .95]).tolist(),
                                        wickets=wickets[:, 0].mean())
        if name == "transfer" and rates is not None:
            pressure = chase_tables(cdf, rates)
            adjusted, _ = play(cdf, draws, seed ^ 0xA1C3, pressure, scores[:, 0])
            margin = adjusted[:, 0] - adjusted[:, 1]
            p = (np.sum(margin > 0) + .5*np.sum(margin == 0) + .5) / (draws + 1)
            report["probs"]["chase"] = p if first == a else 1-p
    return report


def summarize(rows):
    result = evaluate(rows)
    comparisons = [r["deliveries"] for r in rows if r.get("deliveries")]
    if comparisons:
        n = sum(d["n"] for d in comparisons)
        result["delivery_log_loss"] = dict(n=n, **{
            name: sum(d[name] for d in comparisons)/n for name in ("phase", "state")})
    full = [r for r in rows if "runs" in r]
    for name in ("pooled", "era", "transfer"):
        if full:
            result["models"][name]["first_innings"] = dict(
                n=len(full), mae=np.mean([abs(r["innings"][name]["mean"]-r["runs"]) for r in full]),
                coverage90=np.mean([r["innings"][name]["interval90"][0] <= r["runs"]
                                    <= r["innings"][name]["interval90"][1] for r in full]))
    return result


def run(draws, target=None):
    state = Pool()
    chase = Chase()
    rows = []
    for action, (day, mid, league, match) in events():
        if target and day >= target["date"]:
            break
        if action == "update":
            state.update(day, league, match)
            if league == "ipl":
                chase.update(match)
        elif not target and "2018" <= day < "2027":
            info = match["info"]
            outcome = info["outcome"]
            winner = team(outcome.get("winner") or outcome.get("eliminator"))
            if not winner:
                continue
            rates = chase.rates(day)
            result = forecast(state, fixture(match), draws, rates)
            result["deliveries"] = diagnostic(match, rates)
            if winner not in result["teams"]:
                raise ValueError(mid)
            result.update(id=mid, y=int(winner == result["teams"][0]))
            inn = match["innings"][0]
            if "method" not in outcome and info["overs"] == 20:
                result["runs"] = sum(d["runs"]["total"] for o in inn["overs"] for d in o["deliveries"])
            rows.append(result)
    if target:
        return forecast(state, target, draws, chase.rates(target["date"]))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--draws", type=int, default=4096)
    parser.add_argument("--out", type=Path, default=Path("chase-results"))
    args = parser.parse_args()
    if args.fixture:
        result = run(args.draws, json.loads(args.fixture.read_text()))
        print(json.dumps(result, indent=2))
    else:
        args.out.mkdir(exist_ok=False)
        rows = run(args.draws)
        groups = {"development": [r for r in rows if r["date"] < "2026"],
                  "exploratory_2026": [r for r in rows if r["date"] >= "2026"]}
        for period in sorted({r["period"] for r in rows}):
            groups[str(period)] = [r for r in rows if r["period"] == period]
        reports = {name: summarize(group) for name, group in groups.items()}
        manifest = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in [*FILES.values(), *Path(".").glob("*.py")]}
        for name, obj in (("predictions", rows), ("metrics", reports), ("manifest", manifest)):
            (args.out / f"{name}.json").write_text(json.dumps(obj, indent=2, allow_nan=False))
        for name, report in reports.items():
            print(name, report["n_matches"], {k: round(v["log_loss"], 5)
                                              for k, v in report["models"].items()})
