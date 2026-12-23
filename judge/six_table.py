"""One row before every ball: the "Table" section of docs/research/next-six.md.

Run from the repo root:
    PYTHONPATH=. OPENBLAS_NUM_THREADS=1 .venv/bin/python -B <this file> [--dev]

A row is made from `past` only: deliveries already bowled, the over number of the ball
about to be bowled, the announced target, the date's scoring level and ratings fitted
on balls before 1 January of the match's year. The row's own delivery is read only
after the row has been written.
"""

import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

import over_brain as ob
from companion import curve, ratings
from cricket import load

HERE = Path("leap-results")
START = dict(ipl=2016, bbl=2018)
RETIRED = ("retired hurt", "retired not out")

A = ["league", "innings", "legal_bowled", "over_balls", "score", "wickets", "par", "runs_needed", "req_rate",
     "legal_left", "runs_l6", "wkts_l6", "runs_l12", "wkts_l12"]
B = ["str_faced", "str_runs", "non_faced", "non_runs", "since_wkt", "new_batter_unknown", "striker_known", "partner_known"]
C = ["str_bat_runs", "str_bat_out", "non_bat_runs", "non_bat_out", "bowl_runs", "bowl_out", "bowl_runs_m", "bowl_out_m",
     "match_runs", "match_out", "special_runs", "special_out", "over_begun", "bowlers_averaged"]
D = (["dots_l6", "bounds_l6", "mishits_l6", "known_l6", "extras_l6", "dots_l12", "bounds_l12", "mishits_l12", "known_l12", "extras_l12"]
     + [f"{w}_{n}" for w in ("str", "non") for n in ("balls_l6", "runs_l6", "dots_l6", "mishits_l6", "known_l6")]
     + ["spell_vs_expected", "spell_balls", "over_runs", "last_runs", "last_mishit", "last_known", "last_wkt"])
COLS = A + B + C + D
BLOCKS = dict(A=A, B=B, C=C, D=D)
YCOLS = ["runs6", "wkts6", "balls6_available", "runs_over_rest", "wkts_over_rest", "next_ball_runs_total",
         "next_ball_batter_runs", "next_ball_legal", "next_ball_wide", "next_ball_noball", "next_ball_wicket"]


def eligible(m):
    """over_brain.overs' filter, plus: abandoned (no result) matches are not full matches."""
    info, inns = m["info"], [i for i in m["innings"] if not i.get("super_over")][:2]
    out = info["outcome"]
    return len(inns) == 2 and not out.get("method") and out.get("result") != "no result" and inns[1].get("target", {}).get("overs") == 20


def legal(b):
    x = b.get("extras", {})
    return "wides" not in x and "noballs" not in x


def fallen(b):
    return sum(w["kind"] not in RETIRED for w in b.get("wickets", []))


def matchups(s, known, pair, who, h):
    """over_brain_2.build's match-up columns, averaged over the known batters at the crease."""
    j, side = s["players"].get(who), {}
    sort = known.get(who, (0, None))[1]
    for name in ("runs", "out"):
        v, u = [], []
        for p in pair:
            i, hand = s["players"].get(p), known.get(p, (0, None))[0]
            a = s["kind_" + name][sort, hand, h] if sort is not None else 0.0
            a += s["batkind_" + name][i, int(sort >= 2)] if i is not None and sort is not None else 0.0
            v.append(a + (s["bowlhand_" + name][j, hand] if j is not None else 0.0))
            if sort is None:
                continue
            t = s["kind_" + name][sort, :, h]
            e = t[hand] - 0.7 * t[0] - 0.3 * t[1]
            if i is not None:
                bk = s["batkind_" + name][i]
                e += bk[int(sort >= 2)] - 0.6 * bk[0] - 0.4 * bk[1]
            if j is not None:
                bh = s["bowlhand_" + name][j]
                e += bh[hand] - 0.7 * bh[0] - 0.3 * bh[1]
            u.append(e)
        side[name] = float(np.mean(v)) if v else 0.0
        side["x" + name] = float(np.mean(u)) if u else 0.0
    return side


def window(past, legal_at, k):
    """Deliveries from the k-th latest legal ball on, extras after it included."""
    return past[legal_at[-k]:] if len(legal_at) >= k else past


def match_rows(league, m, ctrl, par, fit, known):
    """X rows for one match. `ctrl`: (innings 1/2, over, ordinal) -> '0' or '1'."""
    info = m["info"]
    reg, (r, s) = info["registry"]["people"], fit
    X, keys = [], []
    for k, inn in enumerate([i for i in m["innings"] if not i.get("super_over")][:2]):
        score = inn.get("penalty_runs", {}).get("pre", 0)
        target = inn["target"]["runs"] if k else None
        lost = since_wkt = 0
        past, legal_at = [], []
        ends = [None, None]  # striker, non-striker
        faced = defaultdict(list)  # batter -> (runs, mis-hit or None) per ball faced
        total = defaultdict(int)
        spell = defaultdict(lambda: dict(n=0, sur=0.0, overs=set()))
        for index, o in enumerate(inn["overs"]):
            n, h = o["over"], ratings.phase(o["over"])
            if index:
                ends = ends[::-1]
            for j, b in enumerate(o["deliveries"], 1):
                # ---- the row: nothing below reads `b` ----
                this = [d for d in past if d["over"] == n]
                over_balls = sum(d["legal"] for d in this)
                left = max(1, 6 * (20 - n) - over_balls)
                need = target - score if k else 0
                row = dict(league=int(league == "bbl"), innings=k, legal_bowled=6 * n + min(over_balls, 6), over_balls=over_balls,
                           score=score, wickets=lost, par=par, runs_needed=need, req_rate=6 * need / left if k else 0.0, legal_left=left)
                for size in (6, 12):
                    w = window(past, legal_at, size)
                    row[f"runs_l{size}"] = sum(d["total"] for d in w)
                    row[f"wkts_l{size}"] = sum(d["wk"] for d in w)
                    row[f"dots_l{size}"] = sum(d["total"] == 0 for d in w)
                    row[f"bounds_l{size}"] = sum(d["bound"] for d in w)
                    row[f"mishits_l{size}"] = sum(d["mis"] == 1 for d in w)
                    row[f"known_l{size}"] = sum(d["mis"] is not None for d in w)
                    row[f"extras_l{size}"] = sum(d["extra"] for d in w)
                striker, partner = ends
                for who, p in (("str", striker), ("non", partner)):
                    balls = faced[p] if p else []
                    six = balls[-6:]
                    row[f"{who}_faced"] = len(balls)
                    row[f"{who}_runs"] = total[p] if p else 0
                    row[f"{who}_balls_l6"] = len(six)
                    row[f"{who}_runs_l6"] = sum(c for c, _ in six)
                    row[f"{who}_dots_l6"] = sum(c == 0 for c, _ in six)
                    row[f"{who}_mishits_l6"] = sum(v == 1 for _, v in six)
                    row[f"{who}_known_l6"] = sum(v is not None for _, v in six)
                    for f in ("bat_runs", "bat_out"):
                        row[f"{who}_{f}"] = ob.look(r, f, p, h) if p else ob.NEW[f]
                row.update(since_wkt=since_wkt, new_batter_unknown=int(None in ends),
                           striker_known=int(striker is not None), partner_known=int(partner is not None))
                begun = bool(this)
                if begun:
                    pool = [past[-1]["bowler"]]
                else:
                    # Those who have bowled and have overs left; the last over's bowler may not bowl the next.
                    pool = [p for p, v in spell.items() if len(v["overs"]) < 4 and p != past[-1]["bowler"]] if past else []
                for name, f, table in (("bowl_runs", "bowl_runs", r), ("bowl_out", "bowl_out", r),
                                       ("bowl_runs_m", "bowl_runs", s), ("bowl_out_m", "bowl_out", s)):
                    row[name] = float(np.mean([ob.look(table, f, p, h) for p in sorted(pool)])) if pool else ob.NEW[f]
                pair = [p for p in ends if p]
                side = matchups(s, known, pair, pool[0], h) if begun else dict(runs=0.0, out=0.0, xruns=0.0, xout=0.0)
                row.update(match_runs=side["runs"], match_out=side["out"], special_runs=side["xruns"], special_out=side["xout"],
                           over_begun=int(begun), bowlers_averaged=len(pool))
                today = spell[pool[0]] if begun else dict(n=0, sur=0.0)
                last = past[-1] if past else None
                row.update(spell_vs_expected=today["sur"] / (today["n"] + 24), spell_balls=today["n"],
                           over_runs=sum(d["total"] for d in this),
                           last_runs=last["total"] if last else 0, last_mishit=int(bool(last) and last["mis"] == 1),
                           last_known=int(bool(last) and last["mis"] is not None), last_wkt=int(bool(last) and last["wk"] > 0))
                X.append([row[c] for c in COLS])
                keys.append((k + 1, n, j, striker, partner))

                # ---- the ball is bowled: now it may be read ----
                x = b.get("extras", {})
                bat, non, bowler = reg[b["batter"]], reg[b["non_striker"]], reg[b["bowler"]]
                tag = None if "wides" in x else ctrl.get((k + 1, n, j))
                mis = None if tag is None else int(tag == "0")
                runs, ok, wk = b["runs"]["batter"], legal(b), fallen(b)
                if ok:
                    legal_at.append(len(past))
                past.append(dict(over=n, bowler=bowler, total=b["runs"]["total"], legal=ok, wk=wk, mis=mis,
                                 extra=b["runs"]["extras"], bound=runs in (4, 6) and not b["runs"].get("non_boundary")))
                score += b["runs"]["total"]
                lost += wk
                since_wkt = 0 if wk else since_wkt + ok
                if "wides" not in x:
                    faced[bat].append((runs, mis))
                    total[bat] += runs
                v = spell[bowler]
                v["n"] += 1
                v["overs"].add(n)
                v["sur"] += runs + x.get("wides", 0) + x.get("noballs", 0) - [1.25, 1.27, 1.6][h] - ob.look(r, "bowl_runs", bowler, h)
                ran = runs + x.get("byes", 0) + x.get("legbyes", 0) + max(x.get("wides", 0) - 1, 0)
                ends = [non, bat] if ran % 2 else [bat, non]
                gone = {reg[w["player_out"]] for w in b.get("wickets", [])}
                ends = [None if p in gone else p for p in ends]
    return X, keys


def outcomes(m):
    out = []
    for inn in [i for i in m["innings"] if not i.get("super_over")][:2]:
        flat = [(o["over"], b) for o in inn["overs"] for b in o["deliveries"]]
        for t, (n, b) in enumerate(flat):
            runs = wk = balls = 0
            for _, d in flat[t:]:
                runs += d["runs"]["total"]
                wk += fallen(d)
                balls += legal(d)
                if balls == 6:
                    break
            rest = [d for v, d in flat[t:] if v == n]
            x = b.get("extras", {})
            out.append((runs, wk, balls, sum(d["runs"]["total"] for d in rest), sum(map(fallen, rest)), b["runs"]["total"],
                        b["runs"]["batter"], int(legal(b)), int("wides" in x), int("noballs" in x), int(fallen(b) > 0)))
    return out


def controls():
    with open("leap-results/ballfacts.pkl", "rb") as f:
        rows = pickle.load(f)
    out = defaultdict(dict)
    for r in rows:
        out[r["l"], r["i"]][r["k"], r["o"], r["j"]] = r["ctrl"]
    return out


def all_fits():
    cache = HERE / "next6-fits.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    balls, known = ratings.Balls(), ratings.styles()
    style = ratings.style_arrays(balls, known)
    fits = {}
    for y in range(2016, 2027):
        fits[y] = (ratings.fit(balls, f"{y}-01-01"), ratings.fit(balls, f"{y}-01-01", style=style))
        print("fit", y, flush=True)
    cache.write_bytes(pickle.dumps(fits))
    return fits


def main(dev=False):
    fits, known, ctrl = all_fits(), ratings.styles(), controls()
    X, Y, ids, dates = [], [], [], []
    for league in ("ipl", "bbl"):
        matches = load(f"{league}_json.zip")
        clock = curve.par_clock(matches)
        chosen = [(mid, m) for mid, m in matches if int(m["info"]["dates"][0][:4]) >= START[league] and eligible(m)]
        for mid, m in chosen[::100] if dev else chosen:
            day = m["info"]["dates"][0]
            year = int(day[:4])
            x, keys = match_rows(league, m, ctrl.get((league, mid), {}), clock(day), fits[year], known)
            y = outcomes(m)
            assert len(x) == len(y)
            X += x
            Y += y
            ids += [(league, mid, year, k, n, j) for k, n, j, _, _ in keys]
            dates += [day] * len(x)
    # A free hit is pending: after a no-ball, until a legal ball is bowled.
    legal, noball, free = YCOLS.index("next_ball_legal"), YCOLS.index("next_ball_noball"), [0.0] * len(Y)
    for n in range(1, len(Y)):
        if ids[n][:4] == ids[n - 1][:4]:
            free[n] = float(bool(Y[n - 1][noball] or (free[n - 1] and not Y[n - 1][legal])))
    # D3 is read from text by a model that saw later seasons. It is kept in the table and never used.
    late = [c for c in BLOCKS["D"] if "mishit" in c or "known" in c]
    spell = [c for c in BLOCKS["D"] if c.startswith("spell")]
    blocks = dict(A=BLOCKS["A"] + ["free_hit"], B=BLOCKS["B"], C=BLOCKS["C"], D1=[c for c in BLOCKS["D"] if c not in late + spell], D2=spell, D3=late)
    table = dict(X=np.column_stack([np.asarray(X, np.float32), np.asarray(free, np.float32)]), cols=COLS + ["free_hit"], blocks=blocks, Y=np.asarray(Y, np.int16), ycols=YCOLS, ids=ids, date=dates)
    path = HERE / ("next6-dev.pkl" if dev else "next6.pkl")
    path.write_bytes(pickle.dumps(table, protocol=4))
    print(path, table["X"].shape, table["Y"].shape)


if __name__ == "__main__":
    main("--dev" in sys.argv)
