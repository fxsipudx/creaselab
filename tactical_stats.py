"""One observed next over per comparable prior chase, not action effects."""

import hashlib
import json
import math
import statistics
import zipfile
from collections import defaultdict
from pathlib import Path


ERAS = {
    "bbl": ("Big Bash League", "2020-12-10"),
    "ipl": ("Indian Premier League", "2023-03-31"),
}


def rate(events):
    n = len(events)
    k = sum(events)
    if not n:
        return dict(count=0, matches=0, fraction=None, wilson95=None)
    z = 1.959963984540054
    p = k / n
    centre = (k + z * z / 2) / (n + z * z)
    radius = z * math.sqrt(n * p * (1 - p) + z * z / 4) / (n + z * z)
    return dict(
        count=k,
        matches=n,
        fraction=p,
        wilson95=[0 if not k else centre - radius, 1 if k == n else centre + radius],
    )


def lost(ball):
    return sum(
        w["kind"] not in ("retired hurt", "retired not out")
        for w in ball.get("wickets", [])
    )


def example(data, match):
    name, start = ERAS[data["league"]]
    info = match["info"]
    dates = info["dates"]
    if not (
        info["event"]["name"] == name
        and start <= dates[0] <= dates[-1] < data["date"]
        and info["overs"] == 20
        and info["balls_per_over"] == 6
        and not info["outcome"].get("method")
        and len(match["innings"]) >= 2
    ):
        return None
    chase = match["innings"][1]
    target = chase.get("target", {})
    n = data["completed"]
    overs = chase["overs"]
    if (
        target.get("overs") != 20
        or len(overs) <= n
        or chase.get("super_over")
        or any(o["over"] != i for i, o in enumerate(overs[: n + 1]))
    ):
        return None
    prefix = [b for o in overs[:n] for b in o["deliveries"]]
    if (
        sum(not {"wides", "noballs"}.intersection(b.get("extras", {})) for b in prefix)
        != 6 * n
    ):
        return None
    wickets = sum(map(lost, prefix))
    remaining = (
        target["runs"]
        - chase.get("penalty_runs", {}).get("pre", 0)
        - sum(b["runs"]["total"] for b in prefix)
    )
    # Fixed bands: same over, within one wicket and one required run per over.
    if (
        remaining <= 0
        or wickets >= 10
        or abs(wickets - data["wickets"]) > 1
        or abs(remaining - (data["target"] - data["score"])) > 20 - n
    ):
        return None
    balls = overs[n]["deliveries"]
    if not balls:
        return None
    runs = sum(b["runs"]["total"] for b in balls)
    falls = sum(map(lost, balls))
    legal = sum(
        not {"wides", "noballs"}.intersection(b.get("extras", {})) for b in balls
    )
    if legal != 6 and not (legal < 6 and (runs >= remaining or wickets + falls == 10)):
        return None
    # Winning early counts as meeting pace even in a partial final over.
    met = runs * (20 - n) >= remaining
    group = "all"
    if data["league"] == "bbl" and n >= 10:
        pp = chase.get("powerplays", [])
        starts = [int(p["from"]) for p in pp if p["type"] == "batting"]
        if len(starts) != 1 or not 10 <= starts[0] <= 18:
            group = "unknown"
        elif starts[0] > n:
            group = "not_started"
        elif starts[0] == n:
            group = "start_now"
        else:
            group = "second_surge_over" if starts[0] == n - 1 else "used"
    # Settlement is a label only, never a matching variable.
    outcome = info["outcome"]
    winner = outcome.get("winner") or outcome.get("eliminator")
    won = winner == chase["team"] if winner else None
    return group, (runs, falls > 0, met, won)


def summarize(rows):
    settled = [won for _, _, _, won in rows if won is not None]
    return dict(
        matches=len(rows),
        median_runs=statistics.median(r for r, _, _, _ in rows) if rows else None,
        batting_met_pace=rate([met for _, _, met, _ in rows]),
        batting_met_pace_no_loss=rate([met and not w for _, w, met, _ in rows]),
        bowling_held_below_pace=rate([not met for _, _, met, _ in rows]),
        any_dismissal=rate([w for _, w, _, _ in rows]),
        eventual_chase_won=rate(settled),
        unresolved=len(rows) - len(settled),
    )


def evidence(data, archive):
    groups = defaultdict(list)
    seen = set()
    with zipfile.ZipFile(archive) as z:
        for filename in z.namelist():
            if not filename.endswith(".json"):
                continue
            if filename in seen:
                raise ValueError("Duplicate match ID")
            seen.add(filename)
            row = example(data, json.loads(z.read(filename)))
            if row is not None:
                group, values = row
                groups[group].append(values)
    surge = data["surge"]
    unknown = groups.get("unknown", [])
    if data["league"] == "bbl" and data["completed"] >= 10:
        n = data["completed"]
        if surge == "unused":
            groups = {k: groups[k] for k in ("start_now", "not_started")}
        elif type(surge) is int:
            key = (
                "start_now"
                if surge == n + 1
                else "second_surge_over"
                if surge == n
                else "used"
            )
            groups = {key: groups[key]}
    rows = [v for pool in groups.values() for v in pool]
    return dict(
        archive_sha256=hashlib.sha256(Path(archive).read_bytes()).hexdigest(),
        since=ERAS[data["league"]][1],
        before=data["date"],
        matching="Same over, +/-1 wicket and +/-1 required run per over; each chase uses its own pace.",
        overall=summarize(rows),
        by_surge={k: summarize(v) for k, v in groups.items() if k != "all"},
        excluded_unknown_surge=summarize(unknown)
        if unknown and "unknown" not in groups
        else None,
        conclusion="Observed outcomes only. No causal tactic ranking.",
    )
