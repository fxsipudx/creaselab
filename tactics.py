"""Two-sided regulation chase planning. No forecast issuance or action values."""

import argparse
import json
from datetime import date
from importlib import import_module
from math import ceil
from pathlib import Path

from scoreboard_artifact import load_artifact
from tactical_artifact import evidence_from, load_bundle, probabilities
from tactical_rotation import plans, priority
from tactical_rules import profile
from tactical_stats import evidence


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


def advise(data, model, archive=None, *, bundle=None):
    league, day = data["league"], date.fromisoformat(data["date"])
    if league != model.league or day.year != model.year:
        raise ValueError("Artifact mismatch")
    rules = profile(league, data["date"])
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
    scenarios = {}
    for key, surge in rules.windows(n, data["surge"], restriction).items():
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
    )
    bowling = dict(
        remaining={p: 4 - v for p, v in used.items()},
        blocked_last=sorted(last),
        max_runs_below_pace=pace - 1,
    )
    if n == 19:
        bowling["runs_for_tie"] = need - 1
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
                else "No timing advantage on quotas alone."
                if len(starts) == len(scenarios)
                else "These windows reduce maximum strike coverage under the supplied tier, not necessarily runs conceded."
            ),
        )
        bowling["surge"] = "Coverage is conditional on the batting team's choice."
    elif restriction == 2:
        batting["field"] = bowling[
            "field"
        ] = "At most two outside; no extra field benefit from Surge timing."
    elif data["surge"] != "none":
        active = scenarios.get("announced", {}).get("next_outside_cap") == 2
        batting["surge"] = bowling["surge"] = "active" if active else "finished"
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
    if bundle is not None and archive is not None:
        raise ValueError("Choose one tactical evidence source")
    stats = (
        evidence_from(bundle, data)
        if bundle is not None
        else evidence(data, archive)
        if archive is not None
        else None
    )
    if stats:
        batting["met_pace_without_loss"] = stats["overall"]["batting_met_pace_no_loss"]
        bowling["held_below_pace"] = stats["overall"]["bowling_held_below_pace"]
    return dict(
        rules_version=rules.version,
        opening_powerplay_overs=rules.opening_overs,
        batting=batting,
        bowling=bowling,
        scenarios=scenarios,
        next_over_if_no_wickets=tradeoffs,
        sensitivity=leverage(model, n, score, lost, target),
        historical_evidence=stats,
        interpretation="Quota scenarios use supplied tiers, not player effects. No validated action ranking.",
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("input", type=Path)
    p.add_argument("--artifact", type=Path, required=True)
    p.add_argument("--artifact-hash", required=True)
    p.add_argument("--bundle", type=Path)
    p.add_argument("--bundle-hash")
    p.add_argument(
        "--archive", type=Path, help="Cricsheet ZIP; defaults to <league>_json.zip"
    )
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
    if bool(args.bundle) != bool(args.bundle_hash) or (args.bundle and args.archive):
        p.error("Supply both bundle and trusted hash, without --archive")
    bundle = (
        load_bundle(args.bundle, args.bundle_hash, data["league"], data["date"])
        if args.bundle
        else None
    )
    archive = None if bundle else args.archive or Path(data["league"] + "_json.zip")
    report = advise(data, model, archive, bundle=bundle)
    if bundle:
        report["bundle_sha256"] = args.bundle_hash
        report["history_through"] = bundle["through"]
    if args.prefix:
        overs = json.loads(args.prefix.read_bytes())
        if len(overs) != data["completed"] or any(
            {b["bowler"] for b in over} != set(ids)
            for over, ids in zip(overs, data["overs"], strict=True)
        ):
            raise ValueError("Unexpected bowler or future prefix")
        report["historical_selection"] = (
            dict(
                training_before=model.year,
                history_before=data["date"],
                probabilities=probabilities(
                    bundle, data["score"], data["wickets"], overs
                ),
            )
            if bundle
            else import_module("tactical_choice").forecast(
                data["league"],
                data["date"],
                data["score"],
                data["wickets"],
                data["target"],
                overs,
                archive=archive,
            )
        )
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
