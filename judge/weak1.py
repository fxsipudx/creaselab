"""Does a batter's weak ball help call the next over? Rules: docs/research/weak-ball.md.

    PYTHONPATH=. python judge/weak1.py develop [corrected]
    PYTHONPATH=. python judge/weak1.py exam runs=P wickets=E    # once, for what went forward
"""
import pickle
import sys

import numpy as np
import pandas as pd

import over_brain_2 as ob2
from companion import ratings
from cricket import load

LENGTHS = ("FULL_TOSS", "YORKER", "FULL", "GOOD_LENGTH", "SHORT_OF_A_GOOD_LENGTH", "SHORT")
LINES = dict(OUTSIDE_OFFSTUMP=0, WIDE_OUTSIDE_OFFSTUMP=0, ON_THE_STUMPS=1, DOWN_LEG=2, WIDE_DOWN_LEG=2)
K = 60


def facts():
    d = pd.DataFrame(pickle.load(open("leap-results/ballfacts.pkl", "rb")))
    styles = ratings.styles()
    d["spin"] = d.bowlid.map(lambda p: styles.get(p, (0, None))[1])
    d = d[~d.wide & d.spin.notna()].copy()
    d["spin"] = (d.spin >= 2).astype(int)
    d["year"], d["h"], d["bbl"] = d.d.str[:4].astype(int), d.o.map(ratings.phase), (d.l == "bbl").astype(int)
    d["length"], d["line"] = d.length.map(LENGTHS.index), d.line.map(LINES)
    return d.assign(out=d.out.astype(float), r=d.r.astype(float))


def learn(past):
    """Everything the over's features need, from the balls in `past` only."""
    out = {}
    for fam, size in (("length", 6), ("line", 3)):
        g = past.groupby(["bbl", "h", "spin", fam])
        for v in ("r", "out"):
            x = past[v] - g[v].transform("mean")
            for who in ("batid", "bowlid"):
                q = pd.DataFrame(dict(p=past[who], s=past.spin, t=past[fam], x=x)).groupby(["p", "s", "t"]).x.agg(["sum", "size"])
                tab = {}
                for (p, s, t), a, n in zip(q.index, q["sum"], q["size"]):
                    tab.setdefault((p, s), np.zeros((2, size)))[:, t] = a, n
                out[fam, v, who] = tab
            if fam == "length":
                out["pair", v] = pd.DataFrame(dict(a=past.batid, b=past.bowlid, x=x)).groupby(["a", "b"]).x.agg(["sum", "size"]).T.to_dict("list")
        usual = np.zeros((2, 3, size))
        np.add.at(usual, (past.spin, past.h, past[fam]), 1)
        out[fam, "p"] = usual / usual.sum(2, keepdims=True)
        mix = {}
        for (p, h, t), n in past.groupby(["bowlid", "h", fam]).size().items():
            mix.setdefault((p, h), np.zeros(size))[t] = n
        out[fam, "mix"] = mix
    return out


def against(tab, who, spin):
    """Extra by type, beyond the player's own extra on that pace or spin; and balls by type.

    The rules' own sum pulls in the two rates by different amounts. `corrected` does not.
    """
    x, n = tab.get((who, spin), np.zeros((2, 1)))
    if "corrected" in sys.argv:
        return (x - n * x.sum() / (n.sum() + K)) / (n + K), n
    return x / (n + K) - x.sum() / (n.sum() + K), n


def features(f, pair, who, spin, h, bowled):
    z = dict.fromkeys(("P_r", "P_w", "E_r", "E_w", "H_r", "H_w", "O_r", "O_w"), 0.0)
    for name, v in (("r", "r"), ("w", "out")):
        for bat in pair:
            for fam, size in (("length", 6), ("line", 3)):
                a, _ = against(f[fam, v, "batid"], bat, spin)
                p, m = f[fam, "p"][spin, h], f[fam, "mix"].get((who, h), np.zeros(size))
                z["P_" + name] += float(((m + K * p) / (m.sum() + K) - p) @ (a * np.ones(size)))
                if len(bowled):
                    z["O_" + name] += float((np.bincount(bowled[fam], minlength=size) / len(bowled) - p) @ (a * np.ones(size)))
            a, n = against(f["length", v, "batid"], bat, spin)
            if (n >= K).any():
                worst = np.where(n >= K, a if v == "r" else -a, np.inf).argmin()
                b, _ = against(f["length", v, "bowlid"], who, spin)
                z["E_" + name] += float((b * np.ones(6))[worst])
            s, n = f["pair", v].get((bat, who), (0.0, 0))
            own = 0.0
            for side, p in (("batid", bat), ("bowlid", who)):
                x, c = f["length", v, side].get((p, spin), np.zeros((2, 1)))
                own += x.sum() / (c.sum() + K)
            z["H_" + name] += (s - n * own) / (n + K)
    return {k: v / max(len(pair), 1) for k, v in z.items()}


def pairs():
    """Who was in when each over began."""
    out = {}
    for league in ("ipl", "bbl"):
        for mid, m in load(f"{league}_json.zip"):
            reg = m["info"]["registry"]["people"]
            for k, inn in enumerate([i for i in m["innings"] if not i.get("super_over")][:2]):
                pair = []
                for o in inn["overs"]:
                    out[mid, k, o["over"]] = pair
                    b = o["deliveries"][-1]
                    gone = {reg[w["player_out"]] for w in b.get("wickets", [])}
                    pair = [p for p in (reg[b["batter"]], reg[b["non_striker"]]) if p not in gone]
    return out


def build(rows, d, years):
    styles, who_in = ratings.styles(), pairs()
    over = {k: g for k, g in d.groupby(["i", "k", "o"])}
    none = d.iloc[:0]
    out = {}
    for y in years:
        f = learn(d[d.year < y])
        for r in rows:
            if r["year"] == y:
                sort, key = styles.get(r["bowler"], (0, None))[1], (r["id"], r["innings"], r["over"])
                pair = who_in[key]
                assert len(pair) == r["pair"]
                now = over.get((r["id"], r["innings"] + 1, r["over"]), none)
                out[key] = features(f, pair if sort is not None else [], r["bowler"], int((sort or 0) >= 2), r["h"], now)
    return out


def repeat(d):
    """Is a batter weak against the same type in odd and even matches?"""
    odd = d.i.map({i: n % 2 for n, i in enumerate(sorted(d.i.unique()))})
    a, b = learn(d[odd == 0]), learn(d[odd == 1])
    for v in ("r", "out"):
        for fam in ("length", "line"):
            for spin in (0, 1):
                x = []
                for p, s in a[fam, v, "batid"]:
                    if s == spin and (p, s) in b[fam, v, "batid"]:
                        (u, n), (w, m) = against(a[fam, v, "batid"], p, s), against(b[fam, v, "batid"], p, s)
                        x += [(i, j) for i, j, c, e in zip(u, w, n, m) if c >= K and e >= K]
                print("repeats", v, fam, "spin" if spin else "pace", "%.2f" % np.corrcoef(np.array(x).T)[0, 1], len(x), "pairs")


def main():
    exam = sys.argv[1] == "exam"
    rows, d = pickle.loads(ob2.CACHE.read_bytes()), facts()
    last = 2026 if exam else 2023
    rows, d = [r for r in rows if r["year"] <= last], d[d.year <= last]
    f = build(rows, d, range(2018, last + 1))
    for r in rows:
        r.update(f[r["id"], r["innings"], r["over"]])
    for c in "PEHO":
        ob2.BLOCKS[c] = ((c + "_r",), (c + "_w",))
        ob2.WHOLE.update((c + "_r", c + "_w"))
    if exam:
        picked = dict(a.split("=") for a in sys.argv[2:])
        runs, wickets = (dict(W=base, NEW=base + picked[k]) if k in picked else dict(W=base) for k, base in (("runs", "XD"), ("wickets", "M")))
        years, level = range(2024, 2027), 0.95
    else:
        repeat(d)
        x = pd.DataFrame(f.values())
        print(pd.DataFrame(dict(mean=x.mean(), sd=x.std(), zero=(x == 0).mean())).round(4))
        runs, wickets = (dict(W=base, **{c: base + c for c in "PEHO"}) for base in ("XD", "M"))
        years, level = range(2020, 2024), 0.90
    t, q = ob2.score(rows, years, runs, wickets)
    ob2.report(t, q, runs, wickets, level)


if __name__ == "__main__":
    main()
