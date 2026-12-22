"""Read live T20 scores from ESPN's public scoreboard. Never writes anything."""

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from urllib.request import Request, urlopen

URL = "https://site.api.espn.com/apis/site/v2/sports/cricket/{}/scoreboard"
PLAYS = "https://site.api.espn.com/apis/site/v2/sports/cricket/{}/playbyplay?event={}&limit=700"
SERIES = {"bbl": 8044, "ipl": 8048}


@dataclass(frozen=True)
class Snapshot:
    """One innings-level observation. `legal` counts legal balls in this innings."""

    id: str
    teams: tuple
    start: str
    phase: str  # pre, live, break, done, unsupported
    innings: int = 0
    batting: str | None = None
    first: str | None = None
    score: int = 0
    wickets: int = 0
    legal: int = 0
    target: int | None = None
    winner: str | None = None
    note: str = ""

    def data(self):
        return asdict(self)


def fetch(league, timeout=10):
    with urlopen(
        Request(URL.format(SERIES[league]), headers={"User-Agent": "creaselab"}),
        timeout=timeout,
    ) as r:
        raw = r.read()
    return json.loads(raw), raw, datetime.now(timezone.utc)


def balls(overs):
    """19.5 overs is 119 legal balls. Six balls into an over reads as the next over."""
    whole, _, part = str(overs).partition(".")
    if not whole.isdigit() or part not in ("", "0", "1", "2", "3", "4", "5", "6"):
        raise ValueError(f"Unreadable overs: {overs}")
    return 6 * int(whole) + int(part or 0)


def innings_of(competitor, period):
    for line in competitor.get("linescores") or []:
        if line.get("period") == period and line.get("isBatting"):
            return line
    return None


def snapshot(event):
    c = event["competitions"][0]
    sides = c["competitors"]
    names = tuple(s["team"]["displayName"] for s in sides)
    status = c["status"]
    summary = status.get("summary") or ""
    base = dict(id=str(event["id"]), teams=names, start=event["date"], note=summary)
    state = status["type"]["state"]
    if len(names) != 2:
        return Snapshot(phase="unsupported", **base)
    if state == "pre":
        return Snapshot(phase="pre", **base)
    batting = {
        p: (s["team"]["displayName"], line)
        for p in (1, 2)
        for s in sides
        if (line := innings_of(s, p))
    }
    winners = [
        s["team"]["displayName"] for s in sides if str(s.get("winner")).lower() == "true"
    ]
    if state == "post":
        return Snapshot(
            phase="done",
            winner=winners[0] if len(winners) == 1 else None,
            first=batting[1][0] if 1 in batting else None,
            **base,
        )
    if 1 not in batting:
        return Snapshot(phase="pre", **base)
    first, one = batting[1]
    # The displayed score carries the over allocation, for example (6.2/20 ov, target 150).
    shown = " ".join(str(s.get("score") or "") for s in sides)
    if any(int(a) != 20 for a in re.findall(r"/(\d+)\s*ov", shown)) or re.search(
        r"D/?L|DLS|reduced|revised", summary, re.I
    ):
        return Snapshot(phase="unsupported", first=first, **base)
    period, line, side = 1, one, first
    target = None
    ended = str(one.get("description", "")).lower() in ("all out", "complete", "closed")
    done_first = ended or balls(one["overs"]) >= 120 or int(one["wickets"]) >= 10
    if 2 in batting:
        side, line = batting[2]
        period = 2
    if period == 2 or done_first:
        told = re.search(r"target (\d+)", shown)
        target = int(told[1]) if told else int(one["runs"]) + 1
        if target != int(one["runs"]) + 1:
            return Snapshot(phase="unsupported", first=first, **base)
    if period == 1 and done_first:
        side = next(n for n in names if n != first)
        line = dict(runs=0, wickets=0, overs=0)
    legal = balls(line["overs"])
    return Snapshot(
        phase="break" if target and not legal and not int(line["runs"]) else "live",
        innings=2 if target else 1,
        batting=side,
        first=first,
        score=int(line["runs"]),
        wickets=int(line["wickets"]),
        legal=legal,
        target=target,
        **base,
    )


def checkpoint(before, now):
    """The v1 checkpoint reached at this observation, or None.

    A six-over checkpoint counts only if an earlier poll saw the over in
    progress. A wide at the start of the next over could still be in the score,
    so the recorder also asks `clean_end`. A missed checkpoint is better than a
    wrong one.
    """
    if now.phase == "break":
        return "break" if before and before.innings == 1 else None
    if now.phase != "live" or now.legal not in (36, 60, 90):
        return None
    if not before or before.innings != now.innings:
        return None
    # The overs can tick over before the last ball's runs are added. Look again then.
    caught_up = before.legal == now.legal and (before.score, before.wickets) != (now.score, now.wickets)
    if not (now.legal - 6 < before.legal < now.legal or caught_up):
        return None
    return ("chase" if now.innings == 2 else "first") + str(now.legal // 6)


def ball_list(league, mid, timeout=10):
    url = PLAYS.format(SERIES[league], mid)
    with urlopen(Request(url, headers={"User-Agent": "creaselab"}), timeout=timeout) as r:
        return (json.load(r).get("commentary") or {}).get("items") or []


def clean_end(now, items):
    """True if the score seen is exactly the score when the over's last legal ball was bowled.

    The scoreboard still reads 6.0 overs after a wide in the seventh, so it cannot
    tell the two apart. The ball list can.
    """
    seen = [i["innings"] for i in items if i.get("period") == now.innings and i.get("innings")]
    end = next((x for x in seen if x["balls"] == now.legal), None)
    return end is not None and (end["runs"], end["wickets"]) == (now.score, now.wickets)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()
