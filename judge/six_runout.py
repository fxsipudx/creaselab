"""Run-outs: who is out, and who faces next. The section "Run-outs" in docs/research/next-six.md.

    PYTHONPATH=.:judge python judge/six_runout.py 2020 2021 2022 2023    # with the split against without, from the brains saved by judge/six_start.py
"""

import pickle
import sys
from collections import Counter, defaultdict

import numpy as np

import next1
import six_chain
import six_end
from six_table import HERE, START, eligible, fallen, legal, load


def count(before):
    """(runs, legal, wide, no-ball) -> how often each of (partner out, survivor faces) followed a wicket, in seasons before `before`."""
    out = defaultdict(Counter)
    for league in ("ipl", "bbl"):
        for _, m in load(f"{league}_json.zip"):
            if not START[league] <= int(m["info"]["dates"][0][:4]) < before or not eligible(m):
                continue
            for inn in [i for i in m["innings"] if not i.get("super_over")][:2]:
                balls = [(o["over"], b) for o in inn["overs"] for b in o["deliveries"]]
                for (n, b), (n2, after) in zip(balls, balls[1:]):
                    if not fallen(b):
                        continue
                    x, w = b.get("extras", {}), b["wickets"][0]
                    partner, stays = int(w["player_out"] != b["batter"]), 0
                    if w["kind"] == "run out":
                        left = b["batter"] if partner else b["non_striker"]
                        if left not in (after["batter"], after["non_striker"]):
                            continue
                        stays = int((after["batter"] == left) != (n2 != n))  # ends change after an over
                    elif partner:
                        continue  # a man retired out
                    out[b["runs"]["total"], int(legal(b)), int("wides" in x), int("noballs" in x)][partner, stays] += 1
    return {k: dict(v) for k, v in out.items()}


def compare(years):
    with open(HERE / "next6.pkl", "rb") as f:
        T = pickle.load(f)
    ys, X, cols, got = np.array([int(i[2]) for i in T["ids"]]), T["X"], T["cols"], []
    for year in years:
        at, model = np.flatnonzero(ys == year), pickle.loads((HERE / f"next6-start-{year}.pkl").read_bytes())["model"]
        y = next1.box(T["Y"][at, 0], T["Y"][at, 1])
        new = dict(model, chain=six_chain.run_outs(model["chain"], count(year)))
        P = [six_end.brain(m, X[at], "six") for m in (model, new)]
        got.append((at, *(next1.loss(p, y) for p in P), np.abs(P[1] - P[0]).max(1)))
    at, old, new, move = (np.concatenate(z) for z in zip(*got))
    match, league = np.array([T["ids"][k][0] + T["ids"][k][1] for k in at]), np.array([T["ids"][k][0] for k in at])
    for name, k in (("both", league != ""), ("ipl", league == "ipl"), ("bbl", league == "bbl")):
        print(name, "%+.6f [%+.6f, %+.6f] %d matches" % next1.change(new[k], old[k], match[k]))
    print("largest move of any chance: middle ball %.5f, top 1%% %.5f, most %.5f" % (np.median(move), np.quantile(move, 0.99), move.max()))


if __name__ == "__main__":
    compare([int(y) for y in sys.argv[1:]])
