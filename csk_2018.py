"""Historical alignment, not optimality: CSK in the 2018 IPL."""

import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import numpy as np
from threadpoolctl import threadpool_limits

from compile_tactics import annual, compile_day
from cricket import load
from over_data import charge
from scoreboard_artifact import load_artifact, sha
from scoreboard_v2 import features, fit, history
from tactical_artifact import evidence_from
from tactical_stats import lost
from verify_tactics import replay


CSK = "Chennai Super Kings"
PIN = "79fe8ce553211a337f14f76d6c80a19cf379d2be56eb9b59281ca90ede41e6fe"


def align(p, label):
    order = sorted(range(len(p)), key=p.__getitem__, reverse=True)
    return dict(
        hit=order[0] == label,
        named=order[0] == label != len(p) - 1,
        other=label == len(p) - 1,
        rank=order.index(label) + 1,
        p=p[label],
        loss=-math.log(p[label]),
    )


def summary(rows):
    games = defaultdict(list)
    for r in rows:
        games[r["id"], r["team"]].append(r)
    return dict(
        matches=len(games),
        overs=len(rows),
        **{k: sum(r[k] for r in rows) for k in ("named", "hit", "other")},
        top2=sum(r["rank"] <= 2 for r in rows),
        **{
            k + "_avg": mean(mean(r[k] for r in game) for game in games.values())
            for k in ("hit", "loss", "named", "rotation_loss")
        },
    )


def paired_interval(rows):
    # Cluster both innings together, resampling CSK and non-CSK fixtures separately.
    games = defaultdict(dict)
    for team, records in rows.items():
        for mid in sorted({r["id"] for r in records}):
            games[mid][team] = mean(r["hit"] for r in records if r["id"] == mid)
    rng = np.random.default_rng(42)
    samples = []
    for has_csk in (True, False):
        group = [g for g in games.values() if (CSK in g) == has_csk]
        values = np.array(
            [[g.get(CSK, 0.0), sum(v for t, v in g.items() if t != CSK)] for g in group]
        )
        samples.append(
            values[rng.integers(len(group), size=(10000, len(group)))].sum(axis=1)
        )
    a, b = samples
    delta = a[:, 0] / sum(CSK in g for g in games.values()) - (a[:, 1] + b[:, 1]) / sum(
        len(g) - (CSK in g) for g in games.values()
    )
    return np.quantile(delta, [0.025, 0.975]).tolist()


def turning_points(m, models, table, par, official):
    """Largest within-innings over swings; no cross-innings model jumps."""
    first = m["innings"][0]["team"] == CSK
    target = m["innings"][1]["target"]["runs"]
    changes = []
    checkpoints = {}
    for i, inn in enumerate(m["innings"]):
        score = w = 0
        previous = None
        for n, o in enumerate(inn["overs"], 1):
            balls = o["deliveries"]
            bat = Counter()
            gone = []
            for b in balls:
                score += b["runs"]["total"]
                w += lost(b)
                bat[b["batter"]] += b["runs"]["batter"]
                gone.extend(
                    x["player_out"]
                    for x in b.get("wickets", [])
                    if x["kind"] != "retired hurt"
                )
            if n in (6, 10, 15) and not (i and (score >= target or w >= 10)):
                state = dict(
                    point=("chase" if i else "first") + str(n),
                    score=score,
                    wickets=w,
                    target=target if i else None,
                    limit=120,
                )
                p = official.predict(state)
                checkpoints[state["point"]] = p if first else 1 - p
            if n == len(inn["overs"]):
                break
            if (
                sum(
                    not {"wides", "noballs"}.intersection(b.get("extras", {}))
                    for b in balls
                )
                != 6
            ):
                raise ValueError("Unsupported short over")
            key = i, n * 6
            x = features((i, n * 6, score, w, target if i else None), par, table)
            p = float(models[key].predict_proba([x])[0, 1])
            p = p if first else 1 - p
            if previous is not None:
                changes.append(
                    dict(
                        innings=i + 1,
                        over=n,
                        bowler=balls[0]["bowler"],
                        batter_runs=dict(bat),
                        dismissals=gone,
                        score=f"{score}/{w}",
                        before=previous,
                        after=p,
                        delta=p - previous,
                    )
                )
            previous = p
    p = official.predict(
        dict(point="break", score=0, wickets=0, target=target, limit=120)
    )
    checkpoints["break"] = p if first else 1 - p
    return dict(
        best=max(changes, key=lambda v: v["delta"]),
        worst=min(changes, key=lambda v: v["delta"]),
        checkpoints=checkpoints,
    )


def season():
    archive = Path("ipl_json.zip")
    games = load(archive)
    digest = sha(archive.read_bytes())
    official = load_artifact("artifact-parity-results/ipl-2018.json", PIN, "ipl", 2018)
    if digest != official.archive_hash:
        raise ValueError(
            "CSK replay requires the same archive as the frozen predictions"
        )
    reference = {
        (r["id"], r["innings"], r["over"]): r
        for r in json.loads(Path("over-results/ipl/predictions.json").read_bytes())
        if r["year"] == 2018
    }
    params = annual(games, 2018)
    rows, table, _, _ = history(games, "2018-04-07")
    models = {(i, n): fit(rows, (i, n)) for i in (0, 1) for n in range(6, 120, 6)}
    teams = defaultdict(list)
    cards = []
    previous = set()
    batters = defaultdict(Counter)
    finishers = defaultdict(Counter)
    bowlers = defaultdict(Counter)
    max_error = 0.0
    rolling = []
    for mid, m in games:
        info = m["info"]
        day = info["dates"][0]
        if day[:4] > "2018":
            break
        if len(m["innings"]) < 2 or info["outcome"].get("method"):
            continue
        target = m["innings"][1].get("target", {})
        if target.get("overs") != 20 or not (
            info["outcome"].get("winner")
            or info["outcome"].get("eliminator")
            or info["outcome"].get("bowl_out")
        ):
            continue
        rolling.append((info["dates"][-1], target["runs"] - 1))
        if day[:4] != "2018":
            continue
        for i, inn in enumerate(m["innings"][:2], 1):
            defending = m["innings"][2 - i]["team"]
            for n in range(7, len(inn["overs"]) + 1):
                ref = reference[mid, i, n]
                teams[defending].append(
                    dict(
                        id=mid,
                        team=defending,
                        over=n,
                        rotation_loss=-math.log(ref["rotation"][ref["label"]]),
                        **align(ref["full"], ref["label"]),
                    )
                )
        if CSK not in info["teams"]:
            continue
        snapshot = compile_day(games, "ipl", day, digest, params)
        choices = []
        late = {}
        for r in replay(mid, m, snapshot, reference):
            max_error = max(max_error, r["error"])
            i = r["innings"]
            if i == 2 and r["over"] == 16:
                state = dict(
                    league="ipl",
                    date=day,
                    completed=15,
                    surge="none",
                    target=target["runs"],
                    score=r["score"],
                    wickets=r["wickets"],
                )
                late = dict(
                    state=state,
                    historical=evidence_from(snapshot, state)["overall"][
                        "eventual_chase_won"
                    ],
                )
            if m["innings"][i - 1]["team"] == CSK:
                continue
            opts = r["probs"]
            balls = m["innings"][i - 1]["overs"][r["over"] - 1]["deliveries"]
            label = r["actual"] if r["actual"] in opts else "OTHER"
            choices.append(
                dict(
                    **r,
                    top=max(opts, key=opts.get),
                    selected_p=opts[label],
                    category=label,
                    runs=sum(b["runs"]["total"] for b in balls),
                    dismissals=sum(map(lost, balls)),
                )
            )
        par = mean([total for end, total in rolling if end < day][-100:])
        xi = set(info["players"][CSK])
        order = []
        finish = Counter()
        card = defaultdict(Counter)
        for inn in m["innings"][:2]:
            for o in inn["overs"]:
                for b in o["deliveries"]:
                    if inn["team"] == CSK:
                        for k in ("batter", "non_striker"):
                            if b[k] not in order:
                                order.append(b[k])
                        batters[b["batter"]].update(
                            runs=b["runs"]["batter"],
                            balls=int("wides" not in b.get("extras", {})),
                        )
                        card[b["batter"]].update(
                            runs=b["runs"]["batter"],
                            balls=int("wides" not in b.get("extras", {})),
                        )
                        if o["over"] >= 15:
                            finish[b["batter"]] += b["runs"]["batter"]
                            finishers[b["batter"]].update(
                                runs=b["runs"]["batter"],
                                balls=int("wides" not in b.get("extras", {})),
                            )
                    else:
                        runs, wickets = charge(b)
                        bowlers[b["bowler"]].update(
                            runs=runs,
                            wickets=wickets,
                            balls=int(
                                not {"wides", "noballs"}.intersection(
                                    b.get("extras", {})
                                )
                            ),
                        )
        cards.append(
            dict(
                id=mid,
                date=day,
                opponent=next(t for t in info["teams"] if t != CSK),
                won=info["outcome"]["winner"] == CSK,
                toss=info["toss"],
                chase=m["innings"][1]["team"] == CSK,
                added=sorted(xi - previous) if previous else [],
                xi=sorted(xi),
                order=order,
                batting=card,
                late_chase=late,
                csk_runs_after_15=finish,
                decisions=choices,
                **turning_points(m, models, table, par, official),
            )
        )
        previous = xi
    if len(cards) != 16 or sum(len(c["decisions"]) for c in cards) != len(teams[CSK]):
        raise ValueError("Incomplete CSK season")
    return dict(
        archive_sha256=digest,
        training_through=params["training_through"],
        max_error=max_error,
        teams={t: summary(rs) for t, rs in teams.items()},
        rest=summary([r for t, rs in teams.items() if t != CSK for r in rs]),
        hit_difference_ci=paired_interval(teams),
        cards=cards,
        batters=batters,
        finishers=finishers,
        bowlers=bowlers,
        phases={
            str(lo): summary([r for r in teams[CSK] if lo <= r["over"] <= hi])
            for lo, hi in [(7, 15), (16, 20)]
        },
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        result = season()
    path = Path("csk-2018-results")
    path.mkdir(exist_ok=True)
    (path / "season.json").write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n"
    )
    print(result["teams"][CSK], result["rest"], result["hit_difference_ci"])
