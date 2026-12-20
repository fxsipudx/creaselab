from eras import events
from cricket import fixture, team


def encode(f, league, mid):
    teams = list(f["teams"])
    players = [list(f["xi"][t]) for t in teams]
    if len(teams) != 2 or len(set(teams)) != 2:
        raise ValueError("expected two distinct teams")
    if any(len(p) != 11 for p in players):
        raise ValueError("expected 11 players per team")
    if len(set(players[0] + players[1])) != 22:
        raise ValueError("expected 22 distinct players")
    toss = f["toss"]
    decision = f["decision"]
    if toss not in teams or decision not in ("bat", "field"):
        raise ValueError("invalid toss or decision")
    batting_first = toss if decision == "bat" else teams[1 - teams.index(toss)]
    return {
        "id": mid,
        "date": f["date"],
        "teams": teams,
        "league": league,
        "players": players,
        "bat": 1 if batting_first == teams[0] else -1,
        "toss": 1 if toss == teams[0] else -1,
    }


def read_games(target=None):
    games = []
    skipped = {}
    for kind, (day, mid, k, m) in events():
        if kind != "update":
            continue
        if target is not None and day >= target["date"]:
            continue
        outcome = m["info"]["outcome"]
        raw = outcome.get("winner") or outcome.get("eliminator")
        if not raw:
            continue
        try:
            f = fixture(m)
            row = encode(f, k, mid)
        except (ValueError, KeyError):
            if k == "ipl":
                raise
            skipped[k] = skipped.get(k, 0) + 1
            continue
        winner = team(raw)
        if winner not in row["teams"] or day < row["date"]:
            raise ValueError(mid)
        row["end"] = day
        row["y"] = int(winner == row["teams"][0])
        games.append(row)
    if target is None:
        return games, skipped, None
    return games, skipped, encode(target, "ipl", "fixture")
