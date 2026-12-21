"""Compare portable tactical snapshots with saved walk-forward selection forecasts."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from compile_tactics import annual, compile_day
from cricket import load
from scoreboard_artifact import canonical, sha
from tactical_artifact import evidence_from, load_bundle, probabilities
from tactical_rules import PROFILES, profile
from tactical_stats import evidence, lost


def identified(b, ids):
    return dict(
        b,
        **{k: ids[b[k]] for k in ("bowler", "batter", "non_striker")},
        wickets=[dict(w, player_out=ids[w["player_out"]]) for w in b.get("wickets", [])]
    )


def replay(mid, match, bundle, reference):
    ids = match["info"]["registry"]["people"]
    names = {v: k for k, v in ids.items()}
    for i, inn in enumerate(match["innings"][:2], 1):
        prefix = []
        score = inn.get("penalty_runs", {}).get("pre", 0)
        wickets = 0
        for n, over in enumerate(inn["overs"]):
            balls = over["deliveries"]
            if 6 <= n < 20:
                probs = probabilities(bundle, score, wickets, prefix)
                ref = reference[mid, i, n + 1]
                actual = ids[balls[0]["bowler"]]
                label = actual if actual in probs else "OTHER"
                error = max(
                    abs(v - w) for v, w in zip(probs.values(), ref["full"], strict=True)
                )
                if error > 1e-12 or list(probs)[ref["label"]] != label:
                    raise ValueError((mid, i, n + 1, error))
                yield dict(
                    id=mid,
                    innings=i,
                    over=n + 1,
                    actual=names[actual],
                    probs={names.get(p, p): v for p, v in probs.items()},
                    score=score,
                    wickets=wickets,
                    error=error,
                )
            prefix.append([identified(b, ids) for b in balls])
            score += sum(b["runs"]["total"] for b in balls)
            wickets += sum(map(lost, balls))


def verify(league, day):
    profile(league, day)
    archive = Path(league + "_json.zip")
    matches = load(archive)
    ref = {
        (r["id"], r["innings"], r["over"]): r
        for r in json.loads(
            Path("over-results", league, "predictions.json").read_bytes()
        )
    }
    params = annual(matches, int(day[:4]))
    raw = canonical(
        compile_day(matches, league, day, sha(archive.read_bytes()), params)
    )
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "snapshot.json"
        path.write_bytes(raw)
        b = load_bundle(path, sha(raw), league, day)
    errors = []
    checks = 0
    for mid, m in matches:
        if m["info"]["dates"][0] != day:
            continue
        for row in replay(mid, m, b, ref):
            errors.append(row["error"])
            if row["innings"] == 2 and row["over"] == 11:
                data = dict(
                    league=league,
                    date=day,
                    completed=10,
                    score=row["score"],
                    wickets=row["wickets"],
                    target=m["innings"][1]["target"]["runs"],
                    surge="unused" if league == "bbl" else "none",
                )
                if evidence_from(b, data) != evidence(data, archive):
                    raise ValueError("Different evidence")
                checks += 1
    if not checks:
        raise ValueError("Missing verification chase")
    print(league, day, len(errors), max(errors), checks, len(raw), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--league", choices=PROFILES)
    args = parser.parse_args()
    for league, profiles in PROFILES.items():
        if args.league is None or args.league == league:
            verify(league, profiles[-1].first)
