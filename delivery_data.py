import heapq
import numpy as np
import cricket
import eras
from matchup import Matchups
from profiles import Profiles

RECODE = [0, 1, 1, 1, 2, 1, 3, 4, 5]


def _onehot(size, index):
    vector = np.zeros(size, dtype=float)
    vector[index] = 1.0
    return vector


def _post_2022(day):
    year = day.year if hasattr(day, "year") else int(str(day)[:4])
    return float(year > 2022)


def dataset(matches):
    profiles, matchups = Profiles(), Matchups()
    completed, seen, serial = [], set(), 0
    for mid, match in matches:
        info = match["info"]
        start, completion = info["dates"][0], info["dates"][-1]
        venue = info["venue"]
        people = info["registry"]["people"]
        while completed and completed[0][0] < start:
            end, _, old_match, old_records = heapq.heappop(completed)
            matchups.update(old_match)
            profiles.update(end, old_records)
            seen.update((row[0], row[1]) for row in old_records)
        vectors, factors, lost, records = {}, {}, {}, []
        for innings, over, ball in cricket.balls(match):
            phase = 0 if over < 6 else (1 if over < 15 else 2)
            bat = people[ball["batter"]]
            bowl = people[ball["bowler"]]
            before = lost.get(innings, 0)
            y = RECODE[eras.outcome(ball)]
            records.append((bat, bowl, phase, innings, venue, before, y))
            bat_key = (0, bat, phase)
            bowl_key = (1, bowl, phase)
            if bat_key not in vectors:
                vectors[bat_key] = profiles.vector(start, bat, 0, phase)
            if bowl_key not in vectors:
                vectors[bowl_key] = profiles.vector(start, bowl, 1, phase)
            style_key = (bat, bowl, phase, "style")
            pair_key = (bat, bowl, phase, "pair")
            if style_key not in factors:
                factors[style_key] = np.log(
                    matchups.factor(start, bat, bowl, phase, "style")
                )
            if pair_key not in factors:
                factors[pair_key] = np.log(
                    matchups.factor(start, bat, bowl, phase, "pair")
                )
            context = np.concatenate(
                (
                    _onehot(6, phase * 2 + innings),
                    _onehot(4, min(before // 3, 3)),
                    [_post_2022(start)],
                )
            )
            yield {
                "date": start,
                "through": profiles.through,
                "id": mid,
                "bat": bat,
                "bowl": bowl,
                "phase": phase,
                "y": y,
                "unseen": (bat, bowl) not in seen,
                "context": context,
                "batvec": vectors[bat_key],
                "bowlvec": vectors[bowl_key],
                "style": factors[style_key],
                "pair": factors[pair_key],
            }
            lost[innings] = before + sum(
                wicket.get("kind") != "retired hurt"
                for wicket in ball.get("wickets", [])
            )
        heapq.heappush(completed, (completion, serial, match, records))
        serial += 1
