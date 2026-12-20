import itertools

import numpy as np

MODELS = ("pooled", "A", "B", "C", "D", "E", "unordered", "outcomes")
PAIRS = ("D-B", "D-unordered", "D-outcomes", "C-B", "E-B", "E-D", "unordered-B")


def summarize(records, models=MODELS, pairs=PAIRS):
    grouped = {}
    for row in records:
        grouped.setdefault(row["target"], {}).setdefault(row["year"], []).append(row)

    def stats(rows):
        n = sum(row["n"] for row in rows)
        return {m: sum(row["loss"][m] for row in rows) for m in models}, n

    result = {}
    for target in sorted(grouped):
        seasons = grouped[target]
        years = sorted(seasons)
        rows = [row for year in years for row in seasons[year]]
        total_sums, total_n = stats(rows)
        season_stats = []
        by_year = {}
        for year in years:
            sums, n = stats(seasons[year])
            season_stats.append((sums, n))
            by_year[year] = {m: float(sums[m] / n) for m in models}

        def difference(indices, first, second):
            count = sum(season_stats[i][1] for i in indices)
            if count == 0:
                return None
            first_mean = sum(season_stats[i][0][first] for i in indices) / count
            second_mean = sum(season_stats[i][0][second] for i in indices) / count
            return float(first_mean - second_mean)

        comparisons = {}
        k = len(years)
        for pair in pairs:
            first, second = pair.split("-")
            loo = [
                difference([i for i in range(k) if i != omit], first, second)
                for omit in range(k)
            ]
            draws = [
                difference(ix, first, second)
                for ix in itertools.product(range(k), repeat=k)
            ]
            comparisons[pair] = {
                "delta": difference(range(k), first, second),
                "leave_one_season_out": loo,
                "ci95": [float(x) for x in np.quantile(draws, [0.025, 0.975])],
            }
        result[target] = {
            "n": int(total_n),
            "matches": len({row["id"] for row in rows}),
            "means": {m: float(total_sums[m] / total_n) for m in models},
            "by_year": by_year,
            "comparisons": comparisons,
        }
    return result
