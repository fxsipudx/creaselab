"""Release completed matches strictly before a new forecast date."""

from itertools import groupby


def chronological(matches, update, *, order_by_id=False):
    pending = []
    previous = ""
    for day, group in groupby(matches, lambda item: item[1]["info"]["dates"][0]):
        if day <= previous:
            raise ValueError("Matches must be sorted by start date")
        previous = day
        if order_by_id:
            pending.sort(key=lambda item: item[:2])
        for end, _, match in pending:
            if end < day:
                update(match)
        pending = [item for item in pending if item[0] >= day]
        for mid, match in group:
            end = match["info"]["dates"][-1]
            if end < day:
                raise ValueError("Match ends before it starts")
            pending.append((end, mid, match))
            yield mid, match
