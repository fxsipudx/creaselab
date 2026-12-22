"""Play out the rest of a T20 match ball by ball. See docs/research/futures.md.

    python futures.py build            # cache the ball panel (about a minute)
    python futures.py develop          # 2020-23
    python futures.py exam             # 2024-26, once
"""

import json
import pickle
import sys
import time
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits
from numba import njit, prange
from scipy.optimize import minimize

import batting_brain as bb
import over_brain as ob
from companion import curve, ratings
from cricket import load
from over_study import fit_choice

CACHE = Path("leap-results/futures.pkl")
# Ball outcomes: dot 1 2 3 4 6 wicket wide no-ball
RUNS = np.array([0, 1, 2, 3, 4, 6, 0, 1, 1], float)
K, W, WD, NB = 9, 6, 7, 8
FACED = (0, 2, 6, 12, 20, 35)  # lower edges of "how set is he"
NEW_BAT, NEW_BOWL = (-0.12, 0.012), (0.06, -0.004)


def kind_of(b):
    x, total = b.get("extras", {}), b["runs"]["total"]
    if any(v["kind"] not in ("retired hurt", "retired not out") for v in b.get("wickets", [])):
        return W
    if "wides" in x:
        return WD
    if "noballs" in x:
        return NB
    return {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 4}.get(total, 5)


# ---- one row of inputs; `play` below adds up exactly the same terms
def design(over, chase, par, lost, need_rate, faced, since, br, bo, bnew, wr, wo, wnew):
    """Everything known before the ball. Arrays in, matrix out."""
    n, h = len(over), np.where(over < 6, 0, np.where(over < 15, 1, 2))
    t, X = over / 20.0, []
    X += [over == k for k in range(20)]
    X += [chase * (h == j) for j in range(3)]
    X += [(par - 165) / 20 * (h == j) for j in range(3)]
    X += [lost / 5, lost / 5 * t, np.maximum(0, lost - 6) / 2]
    d = np.where(chase == 1, np.clip(need_rate - par / 20, -8, 12) / 4, 0.0)
    X += [d, d * t, np.maximum(0, d - 0.75), np.maximum(0, -d - 0.75)]
    g = np.searchsorted(FACED, faced, side="right") - 1
    X += [g == j for j in range(6)]
    X += [(g == 0) * (h == 2), (g == 1) * (h == 2), (since < 6) * 1.0]
    X += [br * (h == j) * 4 for j in range(3)] + [bo * (h == j) * 60 for j in range(3)] + [bnew]
    X += [wr * (h == j) * 4 for j in range(3)] + [wo * (h == j) * 60 for j in range(3)] + [wnew]
    return np.column_stack(X).astype(np.float32)


def sources():
    """Batting positions and overs bowled, by player and day, over every archive."""
    pos, use = defaultdict(list), defaultdict(list)
    for _, path in ratings.archives():
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if not name.endswith(".json"):
                    continue
                m = json.loads(z.read(name))
                if m["info"]["gender"] != "male":
                    continue
                g, day = m["info"]["registry"]["people"], m["info"]["dates"][0]
                for inn in m["innings"][:2]:
                    seen = []
                    for o in inn.get("overs", []):
                        for b in o["deliveries"]:
                            for p in (b["batter"], b["non_striker"]):
                                if g[p] not in seen:
                                    seen.append(g[p])
                        if o["deliveries"] and o["over"] < 20:
                            use[g[o["deliveries"][0]["bowler"]]].append((day, o["over"]))
                    for i, p in enumerate(seen):
                        pos[p].append((day, i + 1))
    for d in (pos, use):
        for v in d.values():
            v.sort()
    return pos, use


def habit(use, p, day):
    """Share of his last 40 overs bowled near each over, and how many he has bowled."""
    v = [o for d, o in use.get(p, ()) if d < day][-40:]
    c = np.bincount(v, minlength=20).astype(float) if v else np.zeros(20)
    near = c + 0.5 * np.r_[c[1:], 0] + 0.5 * np.r_[0, c[:-1]]
    return np.log((near + 0.3) / (len(v) + 6)), float(len(v))


def chooser(over, done, rest2, skill, hab, total):
    """Inputs to the captain's choice for one bowler and one over."""
    return [hab, float(done == 0), float(done == 0) * over / 20, done, done * over / 20, float(rest2), skill * 4, min(total, 40) / 40, float(done == 3) * (over < 16)]


threadpool_limits(1)  # many threads make these small products a thousand times slower


def build():
    t0, M = time.time(), load("ipl_json.zip")
    B = ratings.Balls()
    with ThreadPoolExecutor(3) as ex:
        ys = range(2010, 2027)
        fits = dict(zip(ys, ex.map(lambda y: ratings.fit(B, f"{y}-01-01"), ys)))
    del B
    pos, use = sources()
    par, balls, picks, moments, extra = curve.par_clock(M), [], [], [], []
    print("read", round(time.time() - t0))
    for mid, m in M:
        info, day = m["info"], m["info"]["dates"][0]
        y = int(day[:4])
        if y < 2010 or info["outcome"].get("method") or len(m["innings"]) < 2 or m["innings"][1].get("target", {}).get("overs", 20) != 20:
            continue
        r, g, p0, xi, win = fits[y], info["registry"]["people"], par(day), bb.side_now(m), curve.label(m)
        card = {}

        def look(p):
            if p not in card:
                k = r["players"].get(p)
                a, b = (r["bat_balls"][k], r["bowl_balls"][k]) if k is not None else (0, 0)
                hab, tot = habit(use, p, day)
                card[p] = dict(
                    br=[float(ob.look(r, "bat_runs", p, h)) if a else NEW_BAT[0] for h in range(3)], bo=[float(ob.look(r, "bat_out", p, h)) if a else NEW_BAT[1] for h in range(3)], bnew=float(a < 60),
                    wr=[float(ob.look(r, "bowl_runs", p, h)) if b else NEW_BOWL[0] for h in range(3)], wo=[float(ob.look(r, "bowl_out", p, h)) if b else NEW_BOWL[1] for h in range(3)], wnew=float(b < 60),
                    pos=bb.usual(pos, p, day), hab=hab, tot=tot)
            return card[p]

        tg, names = None, info["teams"]
        for k, inn in enumerate(m["innings"][:2]):
            bat = inn["team"]
            fld = next(t for t in names if t != bat)
            sc = lost = leg = 0
            faced, since, seen, spells, start = defaultdict(int), 99, [], defaultdict(list), len(balls)
            per, pend = [], []
            for o in inn["overs"]:
                n = o["over"]
                if n > 19:
                    break
                for b in o["deliveries"]:
                    for q in b.get("replacements", {}).get("match", []):
                        xi[q["team"]].add(g[q["in"]])
                        xi[q["team"]].discard(g.get(q.get("out"), ""))
                who = g[o["deliveries"][0]["bowler"]]
                pool = [p for p in sorted(xi[fld]) if (look(p)["tot"] >= 6 or spells[p]) and len(spells[p]) < 4 and not (spells[p] and spells[p][-1] == n - 1)]
                if who in pool and len(pool) > 1:
                    h = ratings.phase(n)
                    picks.append((y, pool.index(who), np.array([chooser(n, len(spells[p]), bool(spells[p]) and spells[p][-1] == n - 2, card[p]["wr"][h] - 5.5 * card[p]["wo"][h], card[p]["hab"][n], card[p]["tot"]) for p in pool], np.float32)))
                s0, w0 = sc, lost
                for b in o["deliveries"]:
                    a, c, z = g[b["batter"]], look(g[b["batter"]]), look(g[b["bowler"]])
                    h, c9 = ratings.phase(n), kind_of(b)
                    for p in (a, g[b["non_striker"]]):
                        if p not in seen:
                            seen.append(p)
                    balls.append((y, int(mid), k, n, c9, p0, min(lost, 9), (tg - sc) / max(1, 120 - leg) * 6 if tg else 0.0, faced[a], since, c["br"][h], c["bo"][h], c["bnew"], z["wr"][h], z["wo"][h], z["wnew"], b["runs"]["total"]))
                    if c9 in (WD, NB):
                        extra.append((y, c9, b["runs"]["total"]))
                    sc += b["runs"]["total"]
                    ok = c9 not in (WD, NB) and not ({"wides", "noballs"} & set(b.get("extras", {})))
                    leg += ok
                    since += ok
                    faced[a] += "wides" not in b.get("extras", {})
                    if c9 == W:
                        lost, since = lost + 1, 0
                spells[who].append(n)
                per.append((sc - s0, lost - w0))
                for q in pend:
                    if len(q["next"]) < 2:
                        q["next"].append(per[-1])
                if 1 <= n + 1 <= 18 and lost < 10 and o is not inn["overs"][-1] and leg == 6 * (n + 1):
                    e = o["deliveries"][-1]
                    gone = {v["player_out"] for v in e.get("wickets", [])}
                    # the end changes after the over; odd runs already swapped them once
                    odd = (e["runs"]["batter"] + e.get("extras", {}).get("byes", 0) + e.get("extras", {}).get("legbyes", 0)) % 2
                    pr = [e["batter"], e["non_striker"]] if odd else [e["non_striker"], e["batter"]]
                    mates = [g[p] if p not in gone else None for p in pr]
                    rest = sorted((p for p in xi[bat] if p not in seen), key=lambda p: look(p)["pos"])
                    bowlers = [p for p in sorted(xi[fld]) if look(p)["tot"] >= 6 or spells[p]]
                    q = dict(id=mid, year=y, inn=k, n=n + 1, score=sc, lost=lost, since=since, target=tg, par=p0, win=win, next=[], hist=[a[0] for a in per], wk=[a[1] for a in per],
                             bat=[look(p) if p else None for p in mates], faced=[faced[p] if p else 0 for p in mates], order=[look(p) for p in rest],
                             bowl=[(look(p), len(spells[p]), spells[p][-1] if spells[p] else -9) for p in bowlers], start=start, stop=len(balls),
                             other=[look(p) for p in sorted(xi[fld], key=lambda p: look(p)["pos"])], theirs=[look(p) for p in xi[bat] if look(p)["tot"] >= 6])
                    pend = [x for x in pend if len(x["next"]) < 2] + [q]
                    moments.append(q)
            tg = sc + 1
    pickle.dump(dict(balls=np.array(balls, np.float32), picks=picks, moments=moments, extra=extra), open(CACHE, "wb"), 4)
    print("saved", len(balls), len(picks), len(moments), round(time.time() - t0))


def ball_inputs(a):
    return design(a[:, 3], a[:, 2], a[:, 5], a[:, 6], a[:, 7], a[:, 8], a[:, 9], *[a[:, j] for j in range(10, 16)])


def softmax_fit(X, y, weight, ridge=50.0):
    """Multinomial logistic regression; whitening the inputs makes it quick."""
    X, w = X.astype(np.float64), weight / weight.mean()
    sd = np.sqrt((X**2).mean(0)) + 1e-6
    A = np.linalg.cholesky((X / sd).T @ (X / sd * w[:, None]) / len(X) + 1e-3 * np.eye(X.shape[1]))
    T = np.linalg.inv(A).T / sd[:, None]
    Z, hot = (X @ T).astype(np.float32), np.eye(K, dtype=np.float32)[y]
    R = (A.T * 1.0)  # whitened -> standardised, for the penalty
    G = np.linalg.inv(R)

    def loss(b):
        b = b.reshape(-1, K)
        e = Z @ b.astype(np.float32)
        e -= e.max(1, keepdims=True)
        p = np.exp(e)
        p /= p.sum(1, keepdims=True)
        c = G @ b
        f = -(w * np.log(np.maximum(p[np.arange(len(y)), y], 1e-12))).sum() + ridge / 2 * (c**2).sum()
        return f / len(y), ((Z.T @ ((p - hot) * w[:, None].astype(np.float32))).astype(float) + ridge * G.T @ c).ravel() / len(y)

    r = minimize(loss, np.zeros(X.shape[1] * K), jac=True, method="L-BFGS-B", options=dict(maxiter=200, ftol=1e-9, gtol=1e-6))
    return (T @ r.x.reshape(-1, K)).T


def learn(args):
    """Ball model, captain model and match-day spread from seasons before `year`."""
    year, half = args
    D = pickle.load(open(CACHE, "rb"))
    a = D["balls"][D["balls"][:, 0] < year]
    X, y = ball_inputs(a), a[:, 4].astype(int)
    coef = softmax_fit(X, y, 0.5 ** ((year - 1 - a[:, 0]) / half))
    p = np.exp(X @ coef.T - (X @ coef.T).max(1, keepdims=True))
    p /= p.sum(1, keepdims=True)
    # how much a whole innings runs above or below what the model says
    q = [(x[1], x[2]) for x in D["extra"] if x[0] < year]
    v = RUNS.copy()
    for c in (WD, NB):
        v[c] = np.mean([r for k, r in q if k == c])
    res, var = a[:, 16] - p @ v, float((p @ v**2 - (p @ v) ** 2).mean())
    key = a[:, 1] * 2 + a[:, 2]
    u, ix = np.unique(key, return_inverse=True)
    s, n = np.bincount(ix, res), np.bincount(ix)
    mean, noise = s / n, var / n
    both = defaultdict(dict)
    for k, z, w in zip(u, mean, n):
        both[int(k) // 2][int(k) % 2] = z
    pair = np.array([(d[0], d[1]) for d in both.values() if len(d) == 2])
    share = max(0.0, float(np.mean(pair[:, 0] * pair[:, 1])))
    total = max(share, float(np.average(mean**2 - noise, weights=n)))
    P = [x for x in D["picks"] if x[0] < year]
    s0 = np.cumsum([0] + [len(x[2]) for x in P[:-1]])
    sc, be = fit_choice(np.vstack([x[2] for x in P]).astype(float), s0, s0 + np.array([x[1] for x in P]))
    pick = np.asarray(be) / np.asarray(sc.scale_)
    tab = {c: np.bincount([min(r, 7) for k, r in q if k == c], minlength=8) for c in (WD, NB)}
    return dict(year=year, coef=coef, v=v, var=var, share=share, own=total - share, pick=pick, wide=np.cumsum(tab[WD]) / tab[WD].sum(), nob=np.cumsum(tab[NB]) / tab[NB].sum())


@njit(fastmath=True, cache=True)
def play(C, V, pick, wide, nob, par, inn, n0, score0, lost0, since0, target0, faced0, bats, bowls, spell, last, count, th, tilt, order_p, sims, seed, out, watch, legal0, bow0):
    """Futures for one moment, from ball `legal0` of over `n0`; `bow0` is mid-over. bats[side][slot]: rating columns. th: (mean1, mean2, chol)."""
    np.random.seed(seed)
    base = np.zeros((2, 20, K))
    for i in range(2):
        for o in range(20):
            h = 0 if o < 6 else 1 if o < 15 else 2
            for c in range(K):
                base[i, o, c] = C[c, o] + i * C[c, 20 + h] + (par - 165) / 20 * C[c, 23 + h]
    z, u11 = np.zeros(K), np.zeros(12)
    for s in range(sims):
        a, b = np.random.normal(), np.random.normal()
        day = (th[0] + th[2] * a, th[1] + th[3] * a + th[4] * b)
        score, lost, since, target, cur, start = score0, lost0, since0, target0, inn, n0
        r2 = w2 = 0
        fair = 0.0
        first = 1
        res = -1.0
        while True:
            side = cur
            nb, nw = count[side, 0], count[1 - side, 1]
            done, prev = np.zeros(12, np.int64), np.full(12, -9)
            here = cur == inn and first
            if here:
                for j in range(nw):
                    done[j], prev[j] = spell[j], last[j]
                x, y, nxt = 0, 1, 2
                fx, fy = faced0[0], faced0[1]
            else:
                x, y, nxt, fx, fy = 0, 1, 2, 0, 0
                score, lost, since = 0, 0, 99
            # small shuffles of the waiting order, as often as captains make them
            order = np.arange(12)
            for j in range(2 if here else 1, nb - 1):
                if np.random.random() < order_p:
                    order[j], order[j + 1] = order[j + 1], order[j]
            tl = day[cur] * tilt
            over = start
            alive = True
            while over < 20 and alive:
                h = 0 if over < 6 else 1 if over < 15 else 2
                top = -1e9
                for j in range(nw):
                    if done[j] >= 4 or prev[j] == over - 1:
                        u11[j] = -1e9
                        continue
                    q = bowls[side, j]
                    e = (q[9 + over] * pick[0] + (done[j] == 0) * (pick[1] + pick[2] * over / 20) + done[j] * (pick[3] + pick[4] * over / 20) + (prev[j] == over - 2) * pick[5]
                         + (q[h] - 5.5 * q[3 + h]) * 4 * pick[6] + min(q[7], 40.0) / 40 * pick[7] + (done[j] == 3 and over < 16) * pick[8])
                    u11[j] = e - np.log(-np.log(np.random.random()))
                    if u11[j] > top:
                        top = u11[j]
                        w = j
                if top <= -1e9:
                    w = 0
                q = bowls[side, w]
                legal = 0
                if here and over == n0:
                    legal = legal0
                    if bow0 >= 0:
                        w = bow0
                        q = bowls[side, w]
                while legal < 6:
                    near = here and 6 * (over - n0) + legal - legal0 < 12
                    if watch and here and not near:
                        break
                    g = order[x]
                    f = 0 if fx < 2 else 1 if fx < 6 else 2 if fx < 12 else 3 if fx < 20 else 4 if fx < 35 else 5
                    B = bats[side, g]
                    t, l5, l6 = over / 20, lost / 5, max(0, lost - 6) / 2
                    d = 0.0
                    if cur == 1:
                        d = min(12.0, max(-8.0, (target - score) / (120 - 6 * over - legal) * 6 - par / 20)) / 4
                    dh, dl = max(0.0, d - 0.75), max(0.0, -d - 0.75)
                    big = -1e9
                    for c in range(K):
                        cc = C[c]
                        e = base[cur, over, c] + l5 * cc[26] + l5 * t * cc[27] + l6 * cc[28] + d * cc[29] + d * t * cc[30] + dh * cc[31] + dl * cc[32] + cc[33 + f]
                        if h == 2 and f < 2:
                            e += cc[39 + f]
                        if since < 6:
                            e += cc[41]
                        e += B[h] * 4 * cc[42 + h] + B[3 + h] * 60 * cc[45 + h] + B[6] * cc[48] + q[h] * 4 * cc[49 + h] + q[3 + h] * 60 * cc[52 + h] + q[6] * cc[55] + tl * V[c]
                        z[c] = e
                        if e > big:
                            big = e
                    tot = 0.0
                    for c in range(K):
                        z[c] = np.exp(z[c] - big)
                        tot += z[c]
                    if near:
                        for c in range(K):
                            fair += z[c] / tot * (V[c] - 5.5 * (c == 6))
                    r = np.random.random() * tot
                    c = 0
                    while c < K - 1 and r > z[c]:
                        r -= z[c]
                        c += 1
                    run = 0
                    if c == 7 or c == 8:
                        r = np.random.random()
                        tab = wide if c == 7 else nob
                        while run < 7 and r > tab[run]:
                            run += 1
                        if c == 8:
                            fx += 1
                        swap = (run - 1) % 2 == 1
                    else:
                        run = 5 if c == 5 else c if c < 5 else 0
                        run = 6 if c == 5 else run
                        legal += 1
                        since += 1
                        fx += 1
                        swap = run % 2 == 1
                    score += run
                    if near:
                        r2 += run
                    if c == 6:
                        lost += 1
                        since = 0
                        if near:
                            w2 += 1
                        if lost >= 10 or nxt >= nb:
                            alive = False
                            break
                        x = nxt
                        nxt += 1
                        fx = 0
                    elif swap:
                        x, y, fx, fy = y, x, fy, fx
                    if cur == 1 and score >= target:
                        alive = False
                        break
                done[w] += 1
                prev[w] = over
                over += 1
                x, y, fx, fy = y, x, fy, fx
                if watch and here and 6 * (over - n0) - legal0 >= 12:
                    break
            if watch and here:
                break
            if cur == 0:
                target, cur, start, first = score + 1, 1, 0, 0
                out[s, 3] = score
                continue
            res = 0.0 if score >= target else 0.5 if score == target - 1 else 1.0
            out[s, 3] = score if inn == 1 else out[s, 3]
            break
        out[s, 0], out[s, 1], out[s, 2], out[s, 4] = r2, w2, res, fair


@njit(parallel=True, cache=True)
def play_all(C, V, pick, wide, nob, par, num, faced, bats, bowls, spell, last, count, th, tilt, order_p, sims, seed, watch, legal0, bow0):
    m = len(par)
    ev, win, tot = np.zeros((m, 6)), np.zeros(m), np.zeros((m, 2))
    for i in prange(m):
        out = np.zeros((sims, 5))
        play(C, V, pick, wide, nob, par[i], num[i, 0], num[i, 1], num[i, 2], num[i, 3], num[i, 4], num[i, 5], faced[i], bats[i], bowls[i], spell[i], last[i], count[i], th[i], tilt, order_p, sims, seed[i], out, watch, legal0[i], bow0[i])
        r, w = out[:, 0], out[:, 1]
        ev[i, 0], ev[i, 1], ev[i, 2], ev[i, 3], ev[i, 4] = (w >= 1).mean(), (w >= 2).mean(), (r >= 25).mean(), (r <= 10).mean(), r.mean()
        ev[i, 5] = out[:, 4].mean()
        win[i], tot[i, 0], tot[i, 1] = out[:, 2].mean(), out[:, 3].mean(), out[:, 3].std()
    return ev, win, tot


def bat_row(c):
    return c["br"] + c["bo"] + [c["bnew"]]


def bowl_row(c):
    return c["wr"] + c["wo"] + [c["wnew"], c["tot"], 0.0] + list(c["hab"])


def day_view(L, a, m, first):
    """What the match so far says about scoring today, for both innings."""
    S, N = np.zeros(2), np.zeros(2)
    blocks = [(m["inn"], a[m["start"] : m["stop"]])] + ([(0, first)] if m["inn"] else [])
    for k, b in blocks:
        X = ball_inputs(b) @ L["coef"].T
        p = np.exp(X - X.max(1, keepdims=True))
        p /= p.sum(1, keepdims=True)
        S[k], N[k] = float((b[:, 16] - p @ L["v"]).sum()), len(b)
    prior = np.array([[L["share"] + L["own"], L["share"]], [L["share"], L["share"] + L["own"]]]) + 1e-9 * np.eye(2)
    post = np.linalg.inv(np.linalg.inv(prior) + np.diag(N / L["var"]))
    mu, c = post @ (S / L["var"]), np.linalg.cholesky(post)
    return [mu[0], mu[1], c[0, 0], c[1, 0], c[1, 1]]


def forecast(L, balls, moments, sims=1000, seed=7, watch=False, order_p=0.25, today=True):
    m = len(moments)
    par, num, faced = np.zeros(m), np.zeros((m, 6), np.int64), np.zeros((m, 2), np.int64)
    bats, bowls = np.zeros((m, 2, 12, 7)), np.zeros((m, 2, 12, 29))
    spell, last, count, th = np.zeros((m, 12), np.int64), np.full((m, 12), -9), np.zeros((m, 2, 2), np.int64), np.zeros((m, 5))
    first, legal0, bow0, seeds = {}, np.zeros(m, np.int64), np.full(m, -9), np.zeros(m, np.int64)
    for i, q in enumerate(moments):
        k = q["inn"]
        legal0[i], bow0[i], seeds[i] = q.get("legal", 0), q.get("now", -9), seed + q.get("seed", i)
        par[i] = q["par"]
        num[i] = (k, q["n"], q["score"], q["lost"], q["since"], q["target"] or 0)
        rest, now, f = list(q["order"]), [], []
        for c, x in zip(q["bat"], q["faced"]):
            if c is None:
                c, x = (rest.pop(0) if rest else q["bat"][0] or q["bat"][1]), 0
            now.append(c)
            f.append(x)
        mine, other = (now + rest)[:12], q["other"][:11]
        faced[i] = f
        bats[i, k, : len(mine)] = [bat_row(c) for c in mine]
        bats[i, 1 - k, : len(other)] = [bat_row(c) for c in other]
        B = q["bowl"][:12]
        for j, (c, d, e) in enumerate(B):
            bowls[i, k, j], spell[i, j], last[i, j] = bowl_row(c), d, e
        T = q["theirs"][:12]
        bowls[i, 1 - k, : len(T)] = [bowl_row(c) for c in T]
        count[i, k, 0], count[i, 1 - k, 0] = len(mine), len(other)
        count[i, 1 - k, 1], count[i, k, 1] = len(B), len(T)
        if k == 1 and q["id"] not in first:
            whole = balls[(balls[:, 1] == int(q["id"])) & (balls[:, 2] == 0)]
            first[q["id"]] = whole
        th[i] = q["day"] if "day" in q else day_view(L, balls, q, first.get(q["id"])) if today else [0, 0, 0, 0, 0]
    return play_all(L["coef"], L["v"], L["pick"], L["wide"], L["nob"], par, num, faced, bats, bowls, spell, last, count, th, 1 / L["var"], order_p, sims, seeds, watch, legal0, bow0)


def events(q):
    r, w = sum(x[0] for x in q["next"]), sum(x[1] for x in q["next"])
    return [w >= 1, w >= 2, r >= 25, r <= 10]
