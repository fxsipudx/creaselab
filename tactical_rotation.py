"""Exact quota feasibility and restricted-over coverage, not match simulation."""

from functools import lru_cache


def priority(sequence, strike, restricted):
    indices = [21 - i for i, p in enumerate(reversed(sequence), 1) if p in strike]
    return sum(i in restricted for i in indices), sum(21 - i for i in indices)


def plans(used, last, strike, completed, surge):
    if (
        not 0 <= completed < 20
        or not strike <= used.keys()
        or any(type(n) is not int or not 0 <= n <= 4 for n in used.values())
        or not surge <= set(range(completed + 1, 21))
    ):
        raise ValueError("Invalid bowling state")
    names = sorted(used)
    quota = {p: 4 - used[p] for p in names}

    # Names with identical tier, availability and quota are interchangeable.
    # Release the previous bowler only after another bowler is selected.
    def key(left, blocked):
        return tuple(
            sorted((p in strike, q, p == blocked) for p, q in left.items() if q)
        )

    @lru_cache(None)
    def solve(over, pool):
        if over == 21:
            return (0, 0), ()
        left = 21 - over
        if sum(min(q, (left + 1 - int(blocked)) // 2) for _, q, blocked in pool) < left:
            return None
        best = None
        for i, (attack, q, blocked) in enumerate(pool):
            if blocked or (i and pool[i] == pool[i - 1]):
                continue
            after = tuple(
                sorted(
                    (a, r - int(j == i), j == i)
                    for j, (a, r, _) in enumerate(pool)
                    if j != i or r > 1
                )
            )
            rest = solve(over + 1, after)
            if rest is None:
                continue
            (coverage, early), actions = rest
            value = coverage + int(attack and over in surge), early + left * attack
            if best is None or value > best[0]:
                best = value, ((attack, q),) + actions
        return best

    result = {}
    for first in names:
        if first in last or not quota[first]:
            continue
        remaining = quota.copy()
        remaining[first] -= 1
        tail = solve(completed + 2, key(remaining, first))
        if tail is None:
            continue
        path = [first]
        for attack, q in tail[1]:
            p = next(
                p
                for p in names
                if p != path[-1] and (p in strike) == attack and remaining[p] == q
            )
            remaining[p] -= 1
            path.append(p)
        result[first] = path
    return result
