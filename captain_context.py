"""Research-only prefix interactions and matched-panel surprise diagnostics."""

import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from cricket import load
from matchup import Matchups
from over_data import History, candidates, examples
from over_study import choice
from replay_clock import chronological
from scoreboard import LEAGUES
from tactical_stats import lost


TRIGGERS = ("neither", "quiet_or_wicket", "pressure", "both")
TURN = {
    "right arm offbreak": -1,
    "left arm orthodox": 1,
    "right arm legbreak": 1,
    "left arm wrist spin": -1,
}


def role(history, p):
    attempts = np.array([history.phases[p, i][0] for i in range(3)])
    return attempts / (30 + attempts.sum())


def triggers(cost, dismissals, exhausted):
    return TRIGGERS[int(cost <= 6 or dismissals > 0) + 2 * int(cost >= 12 or exhausted)]


def context(inn, ids, hist, meta):
    spells = defaultdict(list)
    faced = Counter()
    score = inn.get("penalty_runs", {}).get("pre", 0)
    wickets = 0
    for i, over in enumerate(inn["overs"]):
        last = set()
        cost = falls = 0
        for ball in over["deliveries"]:
            pid = ids[ball["bowler"]]
            if pid not in last:
                spells[pid].append(i)
                last.add(pid)
            cost += ball["runs"]["total"]
            falls += lost(ball)
            faced[ids[ball["batter"]]] += int("wides" not in ball.get("extras", {}))
        score += cost
        wickets += falls
        n = i + 1
        if not 6 <= n < min(len(inn["overs"]), 20):
            continue
        final = over["deliveries"][-1]
        gone = {w["player_out"] for w in final.get("wickets", [])}
        pair = [
            ids[final[k]] for k in ("batter", "non_striker") if final[k] not in gone
        ]
        fresh = len(pair) < 2 or any(faced[p] == 0 for p in pair)
        hands = sum({"right": 1, "left": -1}.get(meta.hands.get(p), 0) for p in pair)
        roles = {p: role(hist, p) for p in spells}
        capacities = {p: max(0, 4 - len(spells[p])) * roles[p][2] for p in spells}
        pool = sum(capacities.values())
        players = candidates(spells, last)
        rows = []
        for p in players[:-1]:
            e, m, d = roles[p]
            rows.append(
                [
                    e * fresh,
                    e * (falls > 0),
                    (e + m) * (wickets >= 3 or score < 7 * n),
                    (e + m) * (cost <= 6),
                    d * (pool - capacities[p]),
                    d * (n - 1 - spells[p][-1]),
                    d * (len(spells[p]) == 3),
                    TURN.get(meta.styles.get(p), 0) * hands,
                ]
            )
        rows.append([0.0] * 8)
        yield n, players, np.array(rows), triggers(
            cost, falls, any(len(spells[p]) == 4 for p in last)
        )


def panel(matches, meta):
    hist = History()
    for mid, m in chronological(matches, hist.update):
        info = m["info"]
        ids = info["registry"]["people"]
        contexts = (
            (i, *row)
            for i, inn in enumerate(m["innings"][:2])
            if not inn.get("super_over")
            for row in context(inn, ids, hist, meta)
        )
        for a, b in zip(examples(mid, m, hist), contexts, strict=True):
            (_, i, n), _, x, label, runs, wicket = a
            j, k, players, extra, trigger = b
            if (i, n) != (j, k) or len(x) != len(players):
                raise ValueError("Decision mismatch")
            actual = ids[m["innings"][i]["overs"][n]["deliveries"][0]["bowler"]]
            if players[label] != (actual if actual in players else None):
                raise ValueError("Wrong alternative order")
            yield (
                int(info["dates"][0][:4]),
                mid,
                i + 1,
                n + 1,
                np.column_stack((x, extra)),
                label,
                runs,
                wicket,
                trigger,
                "Chennai Super Kings" in info["teams"],
            )


def replay(league, meta):
    rows = list(panel(load(league + "_json.zip"), meta))
    saved = json.loads(Path("over-results", league, "predictions.json").read_bytes())
    ref = {(r["id"], r["innings"], r["over"]): r for r in saved}
    years = np.array([r[0] for r in rows])
    sizes = np.array([len(r[4]) for r in rows])
    starts = np.cumsum(sizes) - sizes
    truth = starts + np.array([r[5] for r in rows])
    x = np.vstack([r[4] for r in rows])
    out = []
    maximum = 0.0
    for year in sorted(set(years)):
        if not 2018 <= year <= 2026:
            continue
        lo, hi = map(int, np.searchsorted(years, [year, year + 1]))
        offset = starts[lo]
        end = starts[hi] if hi < len(rows) else len(x)
        preds = [
            choice(np.ascontiguousarray(x[:end, :width]), starts[:hi], truth, lo)
            for width in (17, 24, 25)
        ]
        for idx in range(lo, hi):
            _, mid, inn, over, options, label, runs, wicket, trigger, csk = rows[idx]
            r = ref.pop((mid, inn, over))
            if (label, runs, wicket) != (r["label"], r["runs"], r["wicket"]):
                raise ValueError("Different outcome")
            sl = slice(starts[idx] - offset, starts[idx] - offset + sizes[idx])
            maximum = max(maximum, float(np.max(np.abs(preds[0][sl] - r["full"]))))
            ps = [float(p[sl][label]) for p in preds]
            out.append(
                dict(
                    league=league,
                    year=int(year),
                    id=mid,
                    innings=inn,
                    over=over,
                    csk18=csk and int(year) == 2018,
                    probabilities=ps,
                    named=label != len(options) - 1,
                    trigger=trigger,
                    surprise=r["full"][label] < 0.1,
                    runs=runs - r["announced_runs"],
                    wicket=wicket - r["announced_wicket"],
                )
            )
    if ref or len(out) != len(saved) or maximum > 1e-10:
        raise ValueError((league, len(out), len(ref), maximum))
    return out, maximum


def bootstrap(keys):
    rng = np.random.default_rng(42)
    groups = defaultdict(list)
    for i, (league, year, _) in enumerate(keys):
        groups[league, year].append(i)
    weights = np.zeros((10000, len(keys)), dtype=np.int16)
    for idx in groups.values():
        n = len(idx)
        weights[:, idx] = rng.multinomial(n, np.full(n, 1 / n), size=10000)
    return weights


def interval(values):
    return np.quantile(values, [0.025, 0.975]).tolist()


def summarize(rows, diagnostic=False):
    games = defaultdict(list)
    for r in rows:
        games[r["league"], r["year"], r["id"]].append(r)
    losses = np.array(
        [
            -np.log([r["probabilities"] for r in game]).mean(axis=0)
            for game in games.values()
        ]
    )
    weights = bootstrap(games)
    delta = losses[:, 1:] - losses[:, :1]
    draws = weights @ delta / len(games)
    ci = interval(draws[:, 0])
    result = dict(
        matches=len(games),
        overs=len(rows),
        baseline=float(losses[:, 0].mean()),
        primary_delta=float(delta[:, 0].mean()),
        primary_ci=ci,
        passed=bool(delta[:, 0].mean() <= -0.005 and ci[1] < 0),
        style_delta_vs_baseline=float(delta[:, 1].mean()),
        style_ci=interval(draws[:, 1]),
        style_increment=float((delta[:, 1] - delta[:, 0]).mean()),
        style_increment_ci=interval(draws[:, 1] - draws[:, 0]),
    )
    if not diagnostic:
        return result
    result["residuals"] = {}
    for trigger in TRIGGERS:
        counts = np.zeros((len(games), 2, 3))
        for i, game in enumerate(games.values()):
            for r in game:
                if r["named"] and r["trigger"] == trigger:
                    counts[i, int(r["surprise"])] += [1, r["runs"], r["wicket"]]
        totals = counts.sum(axis=0)
        resampled = (weights @ counts.reshape(len(games), 6)).reshape(-1, 2, 3)
        if (resampled[:, :, 0] == 0).any() or (totals[:, 0] == 0).any():
            raise ValueError("Insufficient trigger support")
        residuals = totals[:, 1:] / totals[:, :1]
        d = resampled[:, :, 1:] / resampled[:, :, :1]
        result["residuals"][trigger] = dict(
            ordinary=int(totals[0, 0]),
            surprises=int(totals[1, 0]),
            surprise_matches=int((counts[:, 1, 0] > 0).sum()),
            runs=residuals[:, 0].tolist(),
            wicket=residuals[:, 1].tolist(),
            run_difference_ci=interval(d[:, 1, 0] - d[:, 0, 0]),
            wicket_difference_ci=interval(d[:, 1, 1] - d[:, 0, 1]),
        )
    return result


def main():
    meta = Matchups()
    out = Path("captain-context-results")
    out.mkdir(exist_ok=False)
    all_rows = []
    metrics = {}
    for league in LEAGUES:
        rows, error = replay(league, meta)
        all_rows.extend(rows)
        metrics[league] = dict(summarize(rows), max_error=error)
        print(league, metrics[league], flush=True)
    metrics["pooled"] = summarize(all_rows, True)
    metrics["without_csk18"] = summarize([r for r in all_rows if not r["csk18"]])
    for name, obj in (("decisions", all_rows), ("metrics", metrics)):
        (out / f"{name}.json").write_text(json.dumps(obj, allow_nan=False) + "\n")
    print(metrics["pooled"], metrics["without_csk18"])


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
