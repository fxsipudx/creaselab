import datetime, json
import numpy as np
from lineup_data import read_games
from lineup_model import _fit, predict


def expit(x):
    return 1.0 / (1.0 + np.exp(-x))


def loss_vector(y, p):
    eps = np.finfo(float).eps
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return -(y * np.log(p) + (1.0 - y) * np.log1p(-p))


def end_day(row):
    return datetime.date.fromisoformat(str(row["end"])[:10])


def year_rows(rows, year):
    rows = [r for r in rows if r["league"] == "ipl" and int(r["date"][:4]) == year]
    return sorted(rows, key=lambda r: (r["date"], str(r["id"])))


def main():
    games, _, _ = read_games()
    games = sorted(
        (g for g in games if g["date"] < "2026"),
        key=lambda g: (g["date"], str(g["id"])),
    )
    players = sorted({p for g in games for xi in g["players"] for p in xi})
    teams = sorted({(g["league"], t) for g in games for t in g["teams"]})
    pairs = {
        "linked_minus_franchise": ("linked", "franchise"),
        "linked_minus_domestic": ("linked", "domestic"),
        "oracle_minus_franchise": ("oracle", "franchise"),
    }
    deltas = {name: [] for name in pairs}
    n = sum(
        1 for g in games if g["league"] == "ipl" and 2018 <= int(g["date"][:4]) <= 2025
    )
    for seed in range(12):
        rng = np.random.default_rng(seed)
        ability = dict(zip(players, rng.normal(0.0, 0.06, len(players))))
        strength = dict(zip(teams, rng.normal(0.0, 0.18, len(teams))))
        rows = [dict(g) for g in games]
        truth = {}
        for row in rows:
            a, b = row["teams"]
            team_diff = strength[row["league"], a] - strength[row["league"], b]
            player_diff = sum(ability[p] for p in row["players"][0]) - sum(
                ability[p] for p in row["players"][1]
            )
            prob = float(expit(team_diff + player_diff))
            truth[row["id"]] = prob
            row["y"] = int(rng.binomial(1, prob))
        y = []
        pred = {k: [] for k in ("linked", "franchise", "domestic", "oracle")}
        for year in range(2018, 2026):
            test_rows = year_rows(rows, year)
            cutoff = test_rows[0]["date"]
            day = datetime.date.fromisoformat(cutoff)
            history = [r for r in rows if end_day(r) < day]
            ipl_history = [r for r in history if r["league"] == "ipl"]
            test = [
                {k: v for k, v in r.items() if k not in ("y", "end")} for r in test_rows
            ]
            fitted = {
                "linked": _fit(history, "linked", {}, test, day),
                "franchise": _fit(ipl_history, "franchise", {}, test, day),
                "domestic": _fit(ipl_history, "domestic", {}, test, day),
            }
            for i, row in enumerate(test_rows):
                y.append(row["y"])
                pred["oracle"].append(truth[row["id"]])
                for key in ("linked", "franchise", "domestic"):
                    pred[key].append(float(fitted[key][i]))
        y = np.asarray(y, dtype=float)
        losses = {k: loss_vector(y, p) for k, p in pred.items()}
        for name, (left, right) in pairs.items():
            deltas[name].append((losses[left] - losses[right]).tolist())
    means = {name: float(np.mean(values)) for name, values in deltas.items()}
    print(
        json.dumps(
            {
                "label": "synthetic recovery only",
                "n": n,
                "seeds": list(range(12)),
                "deltas": deltas,
                "means": means,
            },
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    main()
