"""Portable dated next-bowler probabilities and matched chase evidence."""

import json
import math
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from scoreboard_artifact import canonical, sha, vector
from tactical_rules import profile
from tactical_stats import lost, matches_state, report


def sources():
    return {
        name: sha(Path(__file__).with_name(name).read_bytes())
        for name in (
            "tactical_artifact.py",
            "tactical_rules.py",
            "tactical_stats.py",
            "scoreboard_artifact.py",
        )
    }


def load_bundle(path, pin, league, day):
    raw = Path(path).read_bytes()
    if sha(raw) != pin:
        raise ValueError("Tactical digest mismatch")
    b = json.loads(raw)
    if (
        canonical(b) != raw
        or b["schema"] != "tactics-v1"
        or b["league"] != league
        or b["day"] != day
        or b["rules"] != profile(league, day).version
        or b["code"] != sources()
        or not date.fromisoformat(b["training_through"])
        <= date.fromisoformat(b["through"])
        < date.fromisoformat(day)
        or b["training_through"][:4] >= day[:4]
    ):
        raise ValueError("Incompatible tactical artifact")
    for k in ("mean", "scale", "beta"):
        vector(b[k], 17)
    if min(b["scale"]) <= 0 or set(b["index"]) != {str(i) for i in range(6, 20)}:
        raise ValueError("Invalid tactical parameters")
    return b


def evidence_from(b, data):
    if (data["league"], data["date"]) != (b["league"], b["day"]):
        raise ValueError("Wrong evidence snapshot")
    groups = defaultdict(list)
    seasons = defaultdict(Counter)
    for w, need, group, values, season in b["index"][str(data["completed"])]:
        if matches_state(data, w, need):
            groups[group].append(values)
            seasons[group][season] += 1
    return report(
        data, groups, seasons, b["available"], set(b["years"]), b["archive_hash"]
    )


def rates(triple, prior):
    n, r, w = triple
    return [(r - 1.35 * n) / (n + prior), (w - 0.05 * n) / (n + prior)]


def probabilities(b, score, wickets, overs):
    """Mirror over_data.snapshot's 17 selection features from a prefix of ID deliveries."""
    n = len(overs)
    if not 6 <= n < 20:
        raise ValueError("Expected 6-19 completed overs")
    spells = defaultdict(list)
    live = defaultdict(lambda: [0, 0, 0])
    runs = falls = 0
    for i, balls in enumerate(overs):
        last = set()
        legal = 0
        for ball in balls:
            if legal == 6:
                raise ValueError("Extra delivery")
            pid = ball["bowler"]
            if pid not in last:
                spells[pid].append(i)
                last.add(pid)
            ex = ball.get("extras", {})
            legal += int(not {"wides", "noballs"}.intersection(ex))
            runs += ball["runs"]["total"]
            falls += lost(ball)
            live[pid][0] += 1
            live[pid][1] += (
                ball["runs"]["batter"] + ex.get("wides", 0) + ex.get("noballs", 0)
            )
            live[pid][2] += sum(
                w["kind"] in b["credit"] for w in ball.get("wickets", [])
            )
        if legal != 6:
            raise ValueError("Incomplete over")
    if (runs, falls) != (score, wickets):
        raise ValueError("Inconsistent prefix")
    final = overs[-1][-1]
    gone = {w["player_out"] for w in final.get("wickets", [])}
    pair = [final[k] for k in ("batter", "non_striker") if final[k] not in gone]
    options = sorted(p for p in spells if p not in last and len(spells[p]) < 4)
    logits = {}
    for p in options + ["OTHER"]:
        used = spells.get(p, [])
        rest = n - 1 - used[-1] if used else 0
        phase = b["phases"].get(p, [[0] * 3] * 3)
        stat = phase[1 if n < 15 else 2]
        total = sum(v[0] for v in phase)
        meetings = [
            sum(b["pairs"].get(p, {}).get(h, [0, 0, 0])[j] for h in pair)
            for j in range(3)
        ]
        other = int(p == "OTHER")
        x = [
            other,
            other * (20 - n),
            other * len(spells),
            len(used),
            int(rest == 1),
            math.log1p(stat[0]),
            rest,
            rest**2,
            stat[0] / (30 + total),
            math.log1p(b["usage"].get(p, {}).get(str(n), 0)),
            *rates(live[p], 12),
            *rates(stat, 100),
            math.log1p(meetings[0]),
            *rates(meetings, 30),
        ]
        logits[p] = math.fsum(
            (v - m) / s * c
            for v, m, s, c in zip(x, b["mean"], b["scale"], b["beta"], strict=True)
        )
    peak = max(logits.values())
    weights = {p: math.exp(v - peak) for p, v in logits.items()}
    denom = math.fsum(weights.values())
    return {p: w / denom for p, w in weights.items()}
