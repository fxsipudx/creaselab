"""Manual forecast issue and settlement. Never backdate an issue."""

import argparse
import hashlib
import json
import math
import re
from datetime import datetime, timedelta, timezone
from importlib import import_module
from pathlib import Path

from scoreboard_artifact import LEAGUES, POINTS, load_artifact


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stamp(text):
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        raise ValueError("A timezone is required")
    return dt.astimezone(timezone.utc)


def folder(root, league, mid):
    if league not in LEAGUES or not re.fullmatch(r"[a-zA-Z0-9_-]+", mid):
        raise ValueError("Invalid fixture key")
    return root / league / mid


def append(path, data):
    encoded = json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":"))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        f.write(encoded + "\n")


def issue(root, league, mid, request, *, artifact=None, artifact_hash=None):
    directory = folder(root, league, mid)
    required = {"teams", "start", "cutoff", "source", "state"}
    if "venue" in request:
        if (
            league != "ipl"
            or request.get("state") is not None
            or not isinstance(request["venue"], str)
            or not request["venue"].strip()
        ):
            raise ValueError("Venue is only for IPL pre-match trees")
        required.add("venue")
    if (
        set(request) != required
        or not isinstance(request["source"], str)
        or not request["source"].strip()
    ):
        raise ValueError("Supply teams, start, cutoff, source and state")
    start, cutoff = stamp(request["start"]), stamp(request["cutoff"])
    teams = request["teams"]
    if (
        not isinstance(teams, list)
        or len(teams) != 2
        or not all(isinstance(t, str) and t.strip() for t in teams)
        or teams[0] == teams[1]
    ):
        raise ValueError("Two distinct teams required")
    state = request["state"]
    pre = state is None
    if (artifact is None) != (artifact_hash is None) or (pre and artifact is not None):
        raise ValueError("Supply artifact and trusted hash together for in-play only")
    point = "pre" if pre else state["point"]
    if not pre and point not in POINTS:
        raise ValueError("Invalid checkpoint")
    previous = list(directory.glob("*.jsonl"))
    if (directory / "result.jsonl").exists():
        raise ValueError("Already settled")
    for path in previous:
        old = json.loads(path.read_text())
        original = old["input"]
        if original["teams"] != teams or stamp(original["start"]) != start:
            raise ValueError("Fixture identity changed")
        if cutoff < stamp(original["cutoff"]) or ("pre", *POINTS).index(point) <= (
            "pre",
            *POINTS,
        ).index(old["point"]):
            raise ValueError("Duplicate or out-of-order checkpoint")
        if original["state"] and state["first"] != original["state"]["first"]:
            raise ValueError("Batting order changed")
    if cutoff > datetime.now(timezone.utc) or (not pre and cutoff < start):
        raise ValueError("Invalid information cutoff")
    if pre:
        if cutoff >= start:
            raise ValueError("Pre-match cutoff must precede start")
        target = teams[0]
        p = 0.5
        version = "coin-v1"
        through = None
        archive_hash = None
        if league == "ipl" and "venue" in request:
            archive = Path("ipl_json.zip")
            archive_hash = digest(archive.read_bytes())
            fixture = dict(
                teams=teams, venue=request["venue"], date=cutoff.date().isoformat()
            )
            forecast = import_module("forecast")
            with import_module("threadpoolctl").threadpool_limits(1):
                prediction = forecast.upcoming(
                    import_module("cricket").load(archive), fixture
                )
            p = prediction["probabilities"]["trees"][target]
            version = "pre-trees-v1"
            through = prediction["through"]
    else:
        if state.get("limit") != 120:
            # v1 was only ever fitted on full innings. Shortened games give nonsense.
            raise ValueError("Scoreboard v1 supports 120-ball innings only")
        if (
            set(state) != {"first", "point", "score", "wickets", "target", "limit"}
            or state["first"] not in teams
        ):
            raise ValueError("Invalid state fields or batting side")
        if artifact is not None:
            compiled = load_artifact(artifact, artifact_hash, league, start.year)
            archive_hash, through = compiled.archive_hash, compiled.through
            p = compiled.predict(state)
        else:
            archive = Path(league + "_json.zip")
            archive_hash = digest(archive.read_bytes())
            scoreboard = import_module("scoreboard")
            with import_module("threadpoolctl").threadpool_limits(1):
                _, history, table, through = scoreboard.replay(
                    import_module("cricket").load(archive),
                    start=start.year,
                    until=start.year,
                )
                features = scoreboard.design(state, table)
                p = float(scoreboard.model(history).predict_proba([features])[0, 1])
        version = "scoreboard-v1"
        target = state["first"]
    now = datetime.now(timezone.utc)
    if pre and now >= start:
        raise ValueError("Cannot issue after scheduled start")
    if not pre and now - start > timedelta(days=1):
        raise ValueError("Historical backfills do not belong in the live ledger")
    code = {
        name: digest(Path(__file__).with_name(name).read_bytes())
        for name in (
            "ledger.py",
            "scoreboard_artifact.py",
            "forecast.py",
            "scoreboard.py",
            "resource_value.py",
            "cricket.py",
            "INPLAY.md",
        )
    }
    row = dict(
        league=league,
        id=mid,
        point=point,
        issued=now.isoformat(),
        input=request,
        input_hash=digest(json.dumps(request, sort_keys=True).encode()),
        archive_hash=archive_hash,
        through=through,
        code=code,
        model=version,
        team=target,
        p=p,
        coin=0.5,
    )
    if artifact is not None:
        row["artifact_hash"] = compiled.artifact_hash
    append(directory / (point + ".jsonl"), row)
    return row


def settle(root, league, mid, winner, source):
    directory = folder(root, league, mid)
    paths = sorted(directory.glob("*.jsonl"))
    if not paths or (directory / "result.jsonl").exists() or not source.strip():
        raise ValueError("Need an open fixture and a result source")
    scores = {}
    now = datetime.now(timezone.utc)
    for path in paths:
        raw = path.read_bytes()
        row = json.loads(raw)
        if now < stamp(row["input"]["start"]) or winner not in [
            *row["input"]["teams"],
            "void",
        ]:
            raise ValueError("Invalid result or fixture not started")
        prob = row["p"] if winner == row["team"] else 1 - row["p"]
        scores[row["point"]] = dict(
            sha256=digest(raw),
            loss=None if winner == "void" else -math.log(max(prob, 1e-15)),
        )
    result = dict(
        id=mid,
        league=league,
        winner=winner,
        source=source,
        settled=now.isoformat(),
        scores=scores,
    )
    append(directory / "result.jsonl", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("ledger"))
    parser.add_argument("league", choices=LEAGUES)
    parser.add_argument("id")
    commands = parser.add_subparsers(dest="action", required=True)
    issuing = commands.add_parser("issue")
    issuing.add_argument("input", type=Path)
    issuing.add_argument("--artifact", type=Path)
    issuing.add_argument("--artifact-hash")
    result = commands.add_parser("settle")
    result.add_argument("winner")
    result.add_argument("source")
    args = parser.parse_args()
    key = (args.root, args.league, args.id)
    row = (
        issue(
            *key,
            json.loads(args.input.read_text()),
            artifact=args.artifact,
            artifact_hash=args.artifact_hash
        )
        if args.action == "issue"
        else settle(*key, args.winner, args.source)
    )
    print(json.dumps(row, indent=2))
