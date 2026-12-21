"""One read-only Sportmonks Cricket v2 observation; never issue automatically."""

import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from http.client import HTTPSConnection
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from ledger import digest, stamp
from scoreboard_artifact import LEAGUES, load_artifact


def fetch(fixture):
    token = os.environ.get("SPORTMONKS_API_TOKEN")
    if not token:
        raise ValueError("SPORTMONKS_API_TOKEN is not configured")
    query = urlencode(dict(api_token=token, include="runs,localteam,visitorteam"))
    conn = HTTPSConnection("cricket.sportmonks.com", timeout=5)
    try:
        conn.request("GET", f"/api/v2.0/fixtures/{fixture}?{query}")
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"Sportmonks HTTP {response.status}")
        raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("Oversized fixture response")
        return raw
    finally:
        conn.close()


def legal_balls(overs):
    whole, _, partial = str(overs).partition(".")
    if not whole.isdigit() or partial not in ("", "0", "1", "2", "3", "4", "5"):
        raise ValueError("Invalid overs notation")
    return int(whole) * 6 + int(partial or 0)


def request(raw, fixture, league_id, venue_zone, observed, max_age):
    f = json.loads(raw)["data"]
    if f["id"] != fixture or f["league_id"] != league_id or f["type"] != "T20":
        raise ValueError("Unexpected fixture, league or format")
    if (
        f["live"] is not True
        or f["super_over"] is not False
        or f.get("winner_team_id") is not None
    ):
        raise ValueError("Not a live regulation fixture")
    if (
        f.get("rpc_target") is not None
        or f.get("rpc_overs") is not None
        or any(
            value is not None
            for side in ("localteam", "visitorteam")
            for value in (f.get(side + "_dl_data") or {}).values()
        )
    ):
        raise ValueError("Revised conditions require manual review")
    start = stamp(f["starting_at"])
    if (
        not start <= observed <= start + timedelta(days=1)
        or start.astimezone(ZoneInfo(venue_zone)).year != start.year
    ):
        raise ValueError("Check fixture date or venue-year boundary")
    names = {}
    for side in ("localteam", "visitorteam"):
        team = f[side]
        if (
            team["id"] != f[side + "_id"]
            or not isinstance(team["name"], str)
            or not team["name"].strip()
        ):
            raise ValueError("Invalid team")
        names[team["id"]] = team["name"]
    if len(set(names.values())) != 2:
        raise ValueError("Ambiguous teams")
    status = f["status"]
    chase = status == "2nd Innings"
    if status not in ("1st Innings", "Innings Break", "2nd Innings"):
        raise ValueError("Not a supported checkpoint")
    innings = {}
    for row in f["runs"]:
        key = str(row["inning"]).removeprefix("S")
        if (
            key in innings
            or row["fixture_id"] != fixture
            or row["team_id"] not in names
            or type(row["score"]) is not int
            or row["score"] < 0
            or type(row["wickets"]) is not int
            or not 0 <= row["wickets"] <= 10
        ):
            raise ValueError("Inconsistent innings data")
        innings[key] = row
    if set(innings) != ({"1", "2"} if chase else {"1"}):
        raise ValueError("Unexpected innings for fixture status")
    first = innings["1"]
    current = innings["2"] if chase else first
    if chase and current["team_id"] == first["team_id"]:
        raise ValueError("Chasing team mismatch")
    age = observed - stamp(current["updated_at"])
    if max_age <= 0 or not timedelta(0) <= age <= timedelta(seconds=max_age):
        raise ValueError("Stale or future scoreboard")
    balls = legal_balls(current["overs"])
    target = None
    if status != "1st Innings":
        length = legal_balls(first["overs"])
        if length > 120 or (length != 120 and first["wickets"] != 10):
            raise ValueError("Cannot infer a regulation target")
        target = first["score"] + 1
    if status == "Innings Break":
        point, score, wickets = "break", 0, 0
    else:
        if balls not in (36, 60, 90) or (
            chase and (current["score"] >= target or current["wickets"] == 10)
        ):
            raise ValueError("Not an active checkpoint")
        point = ("chase" if chase else "first") + str(balls // 6)
        score, wickets = current["score"], current["wickets"]
    state = dict(
        first=names[first["team_id"]],
        point=point,
        score=score,
        wickets=wickets,
        target=target,
        limit=120,
    )
    return dict(
        teams=list(names.values()),
        start=start.isoformat(),
        cutoff=observed.isoformat(),
        source=f"Sportmonks Cricket v2 fixture {fixture} league {league_id} updated {current['updated_at']} sha256:{digest(raw)}",
        state=state,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("league", choices=LEAGUES)
    parser.add_argument("fixture", type=int)
    parser.add_argument("--league-id", type=int, required=True)
    parser.add_argument("--venue-zone", required=True)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--artifact-hash", required=True)
    parser.add_argument("--max-age", type=int, default=10)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a fresh private observation directory")
    raw = fetch(args.fixture)
    draft = request(
        raw,
        args.fixture,
        args.league_id,
        args.venue_zone,
        datetime.now(timezone.utc),
        args.max_age,
    )
    model = load_artifact(
        args.artifact, args.artifact_hash, args.league, stamp(draft["start"]).year
    )
    p = model.predict(draft["state"])
    args.out.mkdir(parents=True, mode=0o700, exist_ok=False)
    (args.out / "fixture.json").write_bytes(raw)
    (args.out / "request.json").write_text(json.dumps(draft, allow_nan=False))
    print(json.dumps(dict(preview_only=True, request=draft, p_first=p), indent=2))


if __name__ == "__main__":
    main()
