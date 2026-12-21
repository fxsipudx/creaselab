"""Exact quota feasibility and restricted-over coverage, not match simulation."""

from collections import Counter
from functools import lru_cache
from itertools import groupby


def bowling_state(data):
    """Validate observed participation separately from current availability."""
    n = data["completed"]
    overs = data["overs"]
    if not isinstance(overs, list) or len(overs) != n:
        raise ValueError("Supply observed bowlers for every completed over")

    def players(group):
        if (
            not isinstance(group, list)
            or any(not isinstance(p, str) or not p.strip() for p in group)
            or len(set(group)) != len(group)
        ):
            raise ValueError("Expected an array of distinct player IDs")
        return set(group)

    eligible = players(data["eligible"])
    strike = players(data.get("strike", []))
    prohibited = players(data.get("cannot_bowl", []))
    if not 1 <= len(eligible) <= 11 or not strike <= eligible or eligible & prohibited:
        raise ValueError("Check eligible and strike player IDs")
    counts = Counter()
    last = set()
    for group in overs:
        current = players(group)
        if not current or current & (last | prohibited):
            raise ValueError("Invalid or consecutive over assignment")
        counts.update(current)
        if any(counts[p] > 4 for p in current):
            raise ValueError("Quota exceeded")
        last = current
    return {p: counts[p] for p in data["eligible"]}, last, strike


def allocations(used, last, completed, strike, reservations=None):
    """Count named full rotations and possible death slots after each choice."""
    if type(completed) is not int or not 6 <= completed < 20:
        raise ValueError("Expected 6-19 completed regulation overs")
    witnesses = plans(used, last, strike, completed, set())
    quota = {p: 4 - used[p] for p in sorted(used)}
    reserved = dict.fromkeys(quota, 0)
    for over, player in (reservations or {}).items():
        if (
            type(over) is not int
            or not max(16, completed + 2) <= over <= 20
            or player not in quota
        ):
            raise ValueError("Reserve an eligible bowler for a later death over")
        reserved[player] |= 1 << (over - 16)
    fixed = sum(reserved.values())

    def pool_key(left, previous, marked):
        return tuple(
            sorted(
                (p in marked, q, p == previous, reserved[p])
                for p, q in left.items()
                if q
            )
        )

    @lru_cache(None)
    def count(over, pool):
        if over == 21:
            return ((0, 1),)
        totals = Counter()
        bit = 1 << (over - 16) if over >= 16 else 0
        for (marked, q, blocked, required), group in groupby(pool):
            if blocked or (fixed & bit and not required & bit):
                continue
            # Equivalent choices share a suffix distribution but each
            # represents a distinct named bowling sequence.
            multiplicity = sum(1 for _ in group)
            rest = list(pool)
            rest.remove((marked, q, blocked, required))
            after = [(m, r, False, mask) for m, r, _, mask in rest]
            if q > 1:
                after.append((marked, q - 1, True, required))
            for mask, ways in count(over + 1, tuple(sorted(after))):
                totals[mask | (bit if marked else 0)] += multiplicity * ways
        return tuple(sorted(totals.items()))

    def witness(first, left):
        if not fixed:
            return witnesses[first]
        path = [first]
        for over in range(completed + 2, 21):
            for name in left:
                if (
                    not left[name]
                    or name == path[-1]
                    or reservations.get(over, name) != name
                ):
                    continue
                left[name] -= 1
                if count(over + 1, pool_key(left, name, set())):
                    path.append(name)
                    break
                left[name] += 1
            else:
                raise RuntimeError("Missing reserved schedule")
        return path

    choices = {}
    for p, q in quota.items():
        if not q or p in last:
            continue
        left = quota.copy()
        left[p] -= 1

        def distribution(marked):
            return count(completed + 2, pool_key(left, p, marked))

        ways = sum(v for _, v in distribution(set()))
        if not fixed and bool(ways) != (p in witnesses):
            raise RuntimeError("Rotation count disagrees with witness solver")
        choice = dict(quota_after=q - 1, completions=ways, sequence=None)
        choices[p] = choice
        if not ways:
            continue
        choice["sequence"] = witness(p, left.copy())

        def slots(marked):
            return [
                [i + 16 for i in range(5) if mask & (1 << i)]
                for mask, _ in distribution(marked)
            ]

        choice["death_options_after"] = {b: slots({b}) for b in quota}
        choice["strike_death_options_after"] = slots(strike)
    return dict(
        remaining=quota,
        blocked_last=sorted(last),
        exhausted=[p for p, q in quota.items() if not q],
        completions=sum(v["completions"] for v in choices.values()),
        feasible_next=[p for p, v in choices.items() if v["completions"]],
        reservations=reservations or {},
        choices=choices,
        interpretation="Named full rotations, not probabilities. Death options after the choice are marginal, not jointly guaranteed.",
    )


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
