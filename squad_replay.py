import heapq

from cricket import Ratings, fixture, team
from squad_value import project
from squads import Squads


def replay(matches, target=None):
    r, s = Ratings(), Squads()
    rows, pending, serial = [], [], 0

    def release(day):
        while pending and pending[0][0] < day:
            end, _, match, f, winner = heapq.heappop(pending)
            r.update(match, f, winner)
            s.update(end, f["xi"])

    def make_row(day, teams, venue, unavailable=None):
        unavailable = unavailable or {}
        a, b = teams
        if a == b:
            raise ValueError("a and b must be distinct")
        x = r.features(dict(date=day, teams=teams, venue=venue), False)
        p = {t: project(s, r, day, t, unavailable.get(t, [])) for t in teams}
        return dict(
            date=day,
            teams=teams,
            through=r.through,
            base=x[:2].tolist(),
            prior=x[2:8].tolist(),
            projections=p,
            diff=[u - v for u, v in zip(p[a]["features"], p[b]["features"])],
        )

    cutoff = target["date"] if target else None
    for mid, match in matches:
        info = match["info"]
        day, end = info["dates"][0], info["dates"][-1]
        if cutoff and day >= cutoff:
            break
        release(day)
        row = None
        if day >= "2018-01-01":
            teams = sorted(team(t) for t in info["teams"])
            row = make_row(day, teams, info["venue"])
        f = fixture(match)
        outcome = info["outcome"]
        winner = team(outcome.get("winner") or outcome.get("eliminator"))
        heapq.heappush(pending, (end, serial, match, f, winner))
        serial += 1
        if row is not None and winner:
            p = row["projections"]
            row.update(
                id=mid,
                y=int(winner == teams[0]),
                hits=sum(len(set(f["xi"][t]) & set(p[t]["xi"])) for t in teams),
                previous_hits=sum(
                    len(set(f["xi"][t]) & set(r.last.get(t, []))) for t in teams
                ),
                covered=sum(len(set(f["xi"][t]) & s.candidates(day, t)) for t in teams),
            )
            rows.append(row)

    target_row = None
    if target:
        day = target["date"]
        release(day)
        teams = [team(t) for t in target["teams"]]
        unavailable = {team(t): v for t, v in target.get("unavailable", {}).items()}
        target_row = make_row(day, teams, target["venue"], unavailable)
    return rows, target_row
