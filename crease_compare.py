import json
from progression_data import stream

LEAGUES = "ipl bbl cpl psl sma t20s_male".split()
COMPS = {
    "faced_0_4_vs_15_29": ((0, 4), (15, 29), ("faced_0_4", "faced_15_29")),
    "faced_0_vs_1_4": ((0, 0), (1, 4), ("faced_0", "faced_1_4")),
}
EVENTS = (("boundary", 1), ("dismissed", 2))


def means(rows):
    rows = list(rows)
    ns = [sum(v[side][0] for v in rows) for side in (0, 1)]
    out = {
        name: [
            sum(v[side][col] for v in rows) / ns[side] if ns[side] else None
            for side in (0, 1)
        ]
        for name, col in EVENTS
    }
    return out, ns


def summarize(cells, labels):
    overlap = {s: v for s, v in cells.items() if v[0][0] and v[1][0]}
    weights = {s: v[0][0] * v[1][0] / (v[0][0] + v[1][0]) for s, v in overlap.items()}
    total_w = sum(weights.values())
    std = {
        name: [
            sum(weights[s] * v[side][col] / v[side][0] for s, v in overlap.items())
            / total_w
            if total_w
            else None
            for side in (0, 1)
        ]
        for name, col in EVENTS
    }
    overlap_raw, overlap_n = means(overlap.values())
    raw, all_n = means(cells.values())
    return {
        "groups": list(labels),
        "raw_means": raw,
        "overlap_raw_means": overlap_raw,
        "standardized_means": std,
        "n_all": all_n,
        "overlap": {
            "strata": len(overlap),
            "unique_batters": [
                len({s[0] for s, v in overlap.items() if v[side][0]}) for side in (0, 1)
            ],
            "n": overlap_n,
        },
    }


def main():
    for league in LEAGUES:
        cells = {name: {} for name in COMPS}
        for mid, year, base, bat_id, faced, watched, runs, y in stream(
            league + "_json.zip"
        ):
            if not 2023 <= int(year) <= 2026:
                continue
            stratum = (bat_id, next(k for k in base if k.startswith("innings_over_")))
            for name, (a, b, labels) in COMPS.items():
                side = (
                    0 if a[0] <= faced <= a[1] else 1 if b[0] <= faced <= b[1] else None
                )
                if side is None:
                    continue
                rec = cells[name].setdefault(stratum, [[0, 0, 0], [0, 0, 0]])
                rec[side][0] += 1
                rec[side][1] += int(y == 2)
                rec[side][2] += int(y == 3)
        comparisons = {
            name: summarize(cells[name], spec[2]) for name, spec in COMPS.items()
        }
        print(
            json.dumps(
                {"league": league, "comparisons": comparisons}, separators=(",", ":")
            )
        )


if __name__ == "__main__":
    main()
