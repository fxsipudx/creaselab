import json
from collections import Counter, defaultdict
from progression_data import stream

LEAGUES = ("ipl", "bbl", "cpl", "psl", "sma", "t20s_male")
COMPS = (
    ("prior_faced_0_4_vs_15_29", ((0, 4), (15, 29)), ("0_4", "15_29")),
    ("prior_faced_0_vs_1_4", ((0, 0), (1, 4)), ("0", "1_4")),
)


def grp(faced, ranges):
    return next((i for i, (lo, hi) in enumerate(ranges) if lo <= faced <= hi), None)


def rate(n, d):
    return n / d if d else None


def pair_counts(a, b):
    ca, cb = Counter(m for m, _ in a), Counter(m for m, _ in b)
    return (
        len(a) * len(b) - sum(ca[m] * cb[m] for m in ca),
        sum(len(b) - cb[m] for m, y in a if y == 2),
        sum(len(b) - cb[m] for m, y in a if y == 3),
        sum(len(a) - ca[m] for m, y in b if y == 2),
        sum(len(a) - ca[m] for m, y in b if y == 3),
    )


def main():
    for league in LEAGUES:
        strata = [defaultdict(lambda: [[], []]) for _ in COMPS]
        raw = [[[0, 0, 0], [0, 0, 0]] for _ in COMPS]
        for mid, year, base, bat_id, faced, watched, runs, y in stream(
            league + "_json.zip"
        ):
            if not 2023 <= year <= 2026:
                continue
            over = next(k for k in base if k.startswith("innings_over_"))
            for c, (_, ranges, _) in enumerate(COMPS):
                g = grp(faced, ranges)
                if g is None:
                    continue
                r = raw[c][g]
                r[0] += 1
                r[1] += int(y == 2)
                r[2] += int(y == 3)
                strata[c][(bat_id, over)][g].append((mid, y))
        out = {"league": league, "comparisons": {}}
        for c, (name, _, sides) in enumerate(COMPS):
            n, batters = [0] * 5, set()
            for (bat_id, _), (a, b) in strata[c].items():
                p = pair_counts(a, b)
                if p[0]:
                    batters.add(bat_id)
                n[:] = [x + z for x, z in zip(n, p)]
            comp = {"pairs": n[0], "batters": len(batters), "sides": {}}
            for g, side in enumerate(sides):
                tot, boundaries, dismissals = raw[c][g]
                comp["sides"][side] = {
                    "pair_boundary_fraction": rate(n[1 + 2 * g], n[0]),
                    "pair_dismissal_fraction": rate(n[2 + 2 * g], n[0]),
                    "raw_rows": tot,
                    "raw_boundary_rate": rate(boundaries, tot),
                    "raw_dismissal_rate": rate(dismissals, tot),
                }
            out["comparisons"][name] = comp
        print(json.dumps(out, separators=(",", ":")))


if __name__ == "__main__":
    main()
