"""Two-sided regulation chase planning. No forecast issuance or action values."""

import argparse
import json
from datetime import date
from importlib import import_module
from math import ceil
from pathlib import Path

from scoreboard_artifact import load_artifact
from tactical_rotation import plans, priority


def leverage(model, completed, score, lost, target):
    if completed not in (6, 10, 15):
        return None
    state = dict(
        point=f"chase{completed}", score=score, wickets=lost, target=target, limit=120
    )
    defend = model.predict(state)
    wicket = 1.0 if lost == 9 else model.predict(dict(state, wickets=lost + 1))
    saved = model.predict(dict(state, score=score - 1)) if score else None
    run = (
        1.0 - defend
        if score + 1 >= target
        else defend - model.predict(dict(state, score=score + 1))
    )
    diff = wicket - defend
    return dict(
        defending=defend,
        chasing=1 - defend,
        extra_wicket_defender_pp=100 * diff,
        extra_run_chaser_pp=100 * run,
        saved_run_defender_pp=None if saved is None else 100 * (saved - defend),
        local_runs_per_wicket=diff / (saved - defend)
        if saved is not None and saved > defend and diff > 0
        else None,
    )


def windows(league, n, surge):
    if league == "ipl":
        if surge != "none":
            raise ValueError("IPL has no Power Surge")
        return {"regulation": set()}
    if surge == "unknown":
        return {"unknown": None}
    if surge == "unused":
        if n >= 19:
            raise ValueError("Confirm the actual Surge start")
        return {f"start_{s}": {s, s + 1} for s in range(max(11, n + 1), 20)}
    if type(surge) is not int or not 11 <= surge <= min(n + 1, 19):
        raise ValueError("Supply the observed or announced Surge start over")
    return {"announced": {s for s in (surge, surge + 1) if s > n}}


def rotation(used, last, strike, n, restricted):
    schedules = plans(used, last, strike, n, restricted)
    if not schedules:
        raise ValueError("No full rotation: check eligibility and quotas")
    values = {p: priority(v, strike, restricted) for p, v in schedules.items()}
    best = max(values.values())
    return dict(
        restricted_overs=sorted(restricted),
        strike_coverage=best[0],
        max_coverage_next=sorted(p for p, v in values.items() if v[0] == best[0]),
        early_use_tiebreak=sorted(p for p, v in values.items() if v == best),
        plans={
            p: dict(sequence=v, restricted_strike=values[p][0])
            for p, v in schedules.items()
        },
    )


def advise(data, model):
    league, day = data["league"], date.fromisoformat(data["date"])
    if league != model.league or day.year != model.year:
        raise ValueError("Artifact mismatch")
    if not (
        (league == "bbl" and date(2026, 12, 12) <= day <= date(2027, 1, 26))
        or (league == "ipl" and day.year == 2026)
    ):
        raise ValueError("Only BBL16 and IPL 2026 rules are supported")
    n, score, lost, target = (
        data[k] for k in ("completed", "score", "wickets", "target")
    )
    if (
        any(type(i) is not int for i in (n, score, lost, target))
        or data["limit"] != 120
        or not 6 <= n < 20
        or not 0 <= lost < 10
        or not 0 <= score < target
    ):
        raise ValueError("Need an active full-length chase after overs 6-19")
    overs = data["overs"]
    if not isinstance(overs, list) or len(overs) != n:
        raise ValueError("Supply observed bowlers for every completed over")
    if any(
        not isinstance(data.get(k, []), list)
        for k in ("eligible", "strike", "cannot_bowl")
    ):
        raise ValueError("Player groups must be arrays")
    used = {p: 0 for p in data["eligible"]}
    strike = set(data["strike"])
    if (
        not strike <= used.keys()
        or not 1 <= len(used) <= 11
        or len(used) != len(data["eligible"])
        or set(data.get("cannot_bowl", [])).intersection(used)
        or any(not isinstance(p, str) or not p.strip() for p in used)
    ):
        raise ValueError("Check eligible and strike player IDs")
    last = set()
    counts = {}
    for group in overs:
        if (
            not isinstance(group, list)
            or not group
            or last.intersection(group)
            or any(not isinstance(pid, str) or not pid.strip() for pid in group)
            or set(data.get("cannot_bowl", [])).intersection(group)
        ):
            raise ValueError("Invalid or consecutive over assignment")
        last = set(group)
        for pid in last:
            counts[pid] = counts.get(pid, 0) + 1
            if counts[pid] > 4:
                raise ValueError("Quota exceeded")
            if pid in used:
                used[pid] += 1
    restriction = data["penalty_outside"]
    if restriction is not None and (
        type(restriction) is not int or not 2 <= restriction <= 5
    ):
        raise ValueError("Use the observed fielding cap or null if unknown")
    scenarios = {}
    for key, surge in windows(league, n, data["surge"]).items():
        if (surge is None and restriction != 2) or restriction is None:
            # Eligibility is known even when field placement is not.
            schedules = plans(used, last, strike, n, set())
            if not schedules:
                raise ValueError("No legal rotation")
            scenarios[key] = dict(
                next_outside_cap=None, feasible_next=sorted(schedules)
            )
            continue
        restricted = set(range(n + 1, 21)) if restriction == 2 else surge or set()
        option = rotation(used, last, strike, n, restricted)
        option["next_outside_cap"] = 2 if n + 1 in restricted else restriction
        scenarios[key] = option
    need = target - score
    left = 120 - 6 * n
    pace = ceil(need / (20 - n))
    batting = dict(
        need=need,
        balls=left,
        wickets_left=10 - lost,
        required_rate=need * 6 / left,
        singles_cushion=left - need,
        pace_target=pace,
        after_six_singles=max(0, need - 6),
        advice=(
            "Rotate strike; singles alone meet the required rate. Avoid forcing a boundary."
            if need <= left
            else f"Find {need-left} extra runs above one per ball. Run twos or attack gaps; replace every dot."
        ),
    )
    bowling = dict(
        remaining={p: 4 - v for p, v in used.items()},
        blocked_last=sorted(last),
        advice=(
            "Deny singles and attack the stumps; conceding six singles an over loses."
            if need <= left
            else f"Hold the next over below {pace} runs to push the chase above its current pace. Protect boundary options."
        ),
    )
    if pace > 12:
        batting[
            "advice"
        ] = "Prioritize boundary opportunities: even two runs every ball is below the required rate."
    if lost == 9:
        batting["advice"] += " Last pair: any dismissal ends the chase."
    if n == 19:
        bowling[
            "advice"
        ] = f"Concede at most {need-1} runs to prevent a regulation chase win; {need-1} ties the scores."
    if restriction is None or (data["surge"] == "unknown" and restriction != 2):
        batting["field"] = "Verify the field restrictions before targeting gaps."
        bowling["field"] = "Confirm the fielding cap before assigning restricted overs."
    elif data["surge"] == "unused" and restriction is not None and restriction != 2:
        least = min(v["strike_coverage"] for v in scenarios.values())
        starts = [
            int(k[6:]) for k, v in scenarios.items() if v["strike_coverage"] == least
        ]
        batting["surge"] = dict(
            lowest_opposing_strike_coverage=least,
            starts=starts,
            advice=(
                "Only one window remains."
                if len(starts) == len(scenarios) == 1
                else "No timing advantage on quotas alone. Choose with the settled pair and field in mind."
                if len(starts) == len(scenarios)
                else "Consider these windows to face fewer strike overs. Recheck after every bowling change."
            ),
        )
        bowling[
            "surge"
        ] = "Plan for the earliest legal window and reassess if deferred."
    elif restriction == 2:
        batting[
            "surge"
        ] = "Only two boundary riders: target uncovered gaps; no extra field benefit from timing."
        bowling["surge"] = "Use the two boundary riders for the highest-risk zones."
    elif data["surge"] != "none":
        active = scenarios.get("announced", {}).get("next_outside_cap") == 2
        batting["surge"] = (
            "Attack gaps outside the ring while restricted."
            if active
            else "Surge finished: reassess the boundary field."
        )
        bowling["surge"] = (
            "Protect the two most exposed boundary zones."
            if active
            else "Restore the permitted boundary cover."
        )
    # Convert both sides' plans to the same next-over score requirements.
    tradeoffs = []
    for runs in sorted({max(0, pace - 2), pace, pace + 2, 6}):
        shortfall = max(0, need - runs)
        tradeoffs.append(
            dict(
                runs=runs,
                still_needed=shortfall,
                rate_after=shortfall * 6 / (left - 6) if left > 6 else None,
                result="chase won"
                if not shortfall
                else "ongoing"
                if left > 6
                else "tie"
                if shortfall == 1
                else "defended",
            )
        )
    return dict(
        batting=batting,
        bowling=bowling,
        scenarios=scenarios,
        next_over_if_no_wickets=tradeoffs,
        sensitivity=leverage(model, n, score, lost, target),
        interpretation="Planning heuristics, not causal win gains. Prefer strike coverage in restricted overs, then earlier use.",
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("input", type=Path)
    p.add_argument("--artifact", type=Path, required=True)
    p.add_argument("--artifact-hash", required=True)
    p.add_argument(
        "--prefix",
        type=Path,
        help="Optional observed chase deliveries with Cricsheet IDs",
    )
    args = p.parse_args()
    data = json.loads(args.input.read_bytes())
    model = load_artifact(
        args.artifact,
        args.artifact_hash,
        data["league"],
        date.fromisoformat(data["date"]).year,
    )
    report = advise(data, model)
    if args.prefix:
        overs = json.loads(args.prefix.read_bytes())
        if len(overs) != data["completed"] or any(
            {b["bowler"] for b in over} != set(ids)
            for over, ids in zip(overs, data["overs"], strict=True)
        ):
            raise ValueError("Unexpected bowler or future prefix")
        report["historical_selection"] = import_module("tactical_choice").forecast(
            data["league"],
            data["date"],
            data["score"],
            data["wickets"],
            data["target"],
            overs,
        )
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
