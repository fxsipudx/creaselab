"""Chain model for "the next six balls" / "the rest of this over": a multinomial-logistic one-ball
model (16 outcome groups), moved forward ball by ball by sums over a compressed state.

State after k legal balls: (runs so far, new wickets 0..3+, which of the two crease places holds a
new batter, which place is on strike, free hit pending). Each state also carries the MEAN, over the
paths that reach it, of each batter's own balls faced / runs / dots and of the "just happened"
counts (ACC below). That mean is the only approximation; simulate() keeps them exactly, path by
path, to measure its cost. No random draws in predict.

fit(X, Y, ids, cols, use) -> model;  predict(model, X, cols, target='six'|'over') -> [n x 10].
"""
import numpy as np
import numba
from numba import njit, prange
from scipy.optimize import minimize

COLS = ("league innings legal_bowled over_balls score wickets par runs_needed req_rate legal_left runs_l6 wkts_l6 runs_l12 wkts_l12 "
        "str_faced str_runs non_faced non_runs since_wkt new_batter_unknown striker_known partner_known "
        "str_bat_runs str_bat_out non_bat_runs non_bat_out bowl_runs bowl_out bowl_runs_m bowl_out_m "
        "match_runs match_out special_runs special_out over_begun bowlers_averaged "
        "dots_l6 bounds_l6 mishits_l6 known_l6 extras_l6 dots_l12 bounds_l12 mishits_l12 known_l12 extras_l12 "
        "str_balls_l6 str_runs_l6 str_dots_l6 str_mishits_l6 str_known_l6 "
        "non_balls_l6 non_runs_l6 non_dots_l6 non_mishits_l6 non_known_l6 "
        "spell_vs_expected spell_balls over_runs last_runs last_mishit last_known last_wkt free_hit").split()
(LEAGUE, INNS, LB, OB, SCORE, WKTS, PAR, NEED, RR, LEFT, R6, W6, R12, W12,
 SF, SR, NF, NR, SINCE, NBU, SKNOWN, PKNOWN,
 SBR, SBO, NBR, NBO, BR, BO, BRM, BOM, MR, MO, SPR, SPO, BEGUN, NAVG,
 DOT6, BND6, MIS6, KN6, EXT6, DOT12, BND12, MIS12, KN12, EXT12,
 SB6, SR6, SD6, SM6, SK6, NB6, NR6, ND6, NM6, NK6,
 SPELLV, SPELLB, OVR, LASTR, LASTM, LASTK, LASTW, FH) = range(64)
NCOL = 64
DSCALE = np.array([3, 2, 2, 5, 1, 4, 2, 3, 8, 2,  3, 6, 2, 2, 4,  3, 6, 2, 2, 4,  .2, 12, 8, 2, 1, 1, 1], float)
NG, NFEAT, RCAP, NACC = 16, 117, 25, 13
GROUPS = ["dot", "1", "2", "3", "4-5", "6+", "W", "W+runs", "wd1", "wd2-4", "wd5+", "nb1", "nb2-4", "nb5+", "wd+W", "nb+W"]
# ACC: 0,1 balls faced by crease place 0/1; 2,3 runs; 4,5 dots; 6 team dots; 7 boundaries; 8 extras;
#      9 legal balls since wicket; 10 last ball's runs; 11 last ball a wicket; 12 runs in current over
ADOT, ABND, AEXT, ASINCE, ALR, ALW, AOVR = 6, 7, 8, 9, 10, 11, 12


def ball_keys(Y, ycols):
    """[n x 5]: total runs, legal, wide, no-ball, wicket of the row's own ball."""
    return np.stack([np.asarray(Y)[:, ycols.index("next_ball_" + n)] for n in ("runs_total", "legal", "wide", "noball", "wicket")], 1).astype(int)


def group_of(t, legal, wide, nb, wk):
    if wide:
        return 14 if wk else (8 if t <= 1 else (9 if t <= 4 else 10))
    if nb:
        return 15 if wk else (11 if t <= 1 else (12 if t <= 4 else 13))
    if wk:
        return 6 if t == 0 else 7
    return t if t <= 3 else (4 if t <= 5 else 5)


def classes(Y, ycols):
    return np.array([group_of(*k) for k in ball_keys(Y, ycols)])


def variants(Y, ycols):
    """Every exact (runs, legal, wide, nb, wicket) seen in training, its group and its share of the group."""
    K = ball_keys(Y, ycols)
    bat = np.asarray(Y)[:, ycols.index("next_ball_batter_runs")].astype(float)
    u, inv, n = np.unique(K, axis=0, return_inverse=True, return_counts=True)
    V = np.zeros((len(u), 9))  # group, share, runs, legal, wide, nb, wicket, batter runs, runs run
    for i, (t, legal, wide, nb, wk) in enumerate(u):
        ran = max(t - 1, 0) if (wide or nb) else t
        if (not (wide or nb) and t in (4, 6)) or ((wide or nb) and t >= 5):
            ran = 0
        V[i] = group_of(t, legal, wide, nb, wk), n[i], t, legal, wide, nb, wk, bat[inv == i].mean(), ran
    for g in range(NG):
        m = V[:, 0] == g
        V[m, 1] /= V[m, 1].sum()
    return V


@njit(cache=False)
def feats(v, f):
    for i in range(f.size):
        f[i] = 0.0
    lg, inn, lb, ob = v[LEAGUE], v[INNS], v[LB], v[OB]
    over = min(int(lb // 6), 19)
    death = 1.0 if over >= 15 else 0.0
    pp = 1.0 if over < 6 else 0.0
    w = min(int(v[WKTS]), 9)
    left = max(v[LEFT], 1.0)
    f[0] = 1; f[1] = lg; f[2] = inn; f[3] = lg * inn; f[4] = (v[PAR] - 166) / 10
    f[5 + over] = 1
    f[25 + min(int(ob), 5)] = 1
    f[31] = lg * pp; f[32] = lg * death
    if w > 0:
        f[32 + w] = 1
    f[42] = w / 10 * lb / 120; f[43] = w / 10 * death
    f[44] = (v[SCORE] - v[PAR] * lb / 120) / 20
    f[45] = (v[SCORE] * 6 / max(lb, 12.0) - v[PAR] / 20) / 3
    if inn > 0:
        rr = min(v[RR], 36.0) / 6
        need = v[NEED]
        f[46] = rr; f[47] = rr * rr / 6
        f[48] = 1.0 if need <= 6 else 0.0
        f[49] = 1.0 if 6 < need <= 15 else 0.0
        f[50] = 1.0 if rr > 2 else 0.0
        f[51] = 1.0 if rr < 1 else 0.0
        f[52] = rr if left <= 30 else 0.0
    f[53] = 1.0 if left <= 6 else 0.0
    f[54] = 1.0 if left <= 12 else 0.0
    f[55] = v[R6] / 10; f[56] = v[W6]; f[57] = v[R12] / 20; f[58] = v[W12]
    sf = v[SF]
    f[59] = np.log1p(sf); f[60] = 1.0 if sf < 1 else 0.0; f[61] = 1.0 if sf < 6 else 0.0
    f[62] = sf / 30; f[63] = v[SR] / 30; f[64] = (v[SR] + 8) / (sf + 6) - 1.3
    f[65] = np.log1p(v[NF]); f[66] = v[NR] / 30
    f[67] = 1.0 if v[SINCE] < 6 else 0.0; f[68] = v[SINCE] / 30
    f[69] = v[NBU]; f[70] = v[SKNOWN]; f[71] = np.log1p(sf) * death
    f[72] = v[SBR] * 5; f[73] = v[SBO] * 50; f[74] = v[NBR] * 5; f[75] = v[NBO] * 50
    f[76] = v[BR] * 5; f[77] = v[BO] * 50; f[78] = v[BRM] * 5; f[79] = v[BOM] * 50
    f[80] = v[MR] * 5; f[81] = v[MO] * 50; f[82] = v[SPR] * 5; f[83] = v[SPO] * 50
    f[84] = v[BEGUN]; f[85] = v[NAVG] / 5; f[86] = v[SBR] * 5 * death
    f[87] = v[BR] * 5 * v[BEGUN]; f[88] = v[BO] * 50 * v[BEGUN]
    for i in range(27):
        f[89 + i] = v[DOT6 + i] / DSCALE[i]
    f[116] = v[FH]


def design(X):
    F = np.empty((len(X), NFEAT), np.float32)
    f = np.zeros(NFEAT)
    for n in range(len(X)):
        feats(X[n], f)
        F[n] = f
    return F


def fit_logit(F, c, lam, iters=250):
    n, d = F.shape
    Yh = np.zeros((n, NG), np.float32)
    Yh[np.arange(n), c] = 1
    prior = np.log((Yh.sum(0) + 1) / (n + NG))
    pen = np.full((d, 1), lam, np.float32)
    pen[0] = 0

    def obj(w):
        W = w.reshape(d, NG).astype(np.float32)
        z = F @ W + prior.astype(np.float32)
        z -= z.max(1, keepdims=True)
        e = np.exp(z)
        s = e.sum(1, keepdims=True)
        ll = float(np.sum(np.log(s[:, 0]), dtype=np.float64) - np.sum(z[np.arange(n), c], dtype=np.float64))
        g = F.T @ (e / s - Yh) + pen * W
        ll += 0.5 * float(np.sum(pen * W * W))
        return ll / n, g.ravel().astype(np.float64) / n

    res = minimize(obj, np.zeros(d * NG), jac=True, method="L-BFGS-B", options=dict(maxiter=iters, maxcor=30, ftol=1e-9, gtol=1e-6))
    W = res.x.reshape(d, NG)
    W[0] += prior
    return W


@njit(cache=False)
def virtual(x, v, k, r, nw, cfg, a, moved, avg, new, use):
    """The row as it would look after k legal balls, r runs, nw wickets, with accumulators a."""
    for i in range(NCOL):
        v[i] = x[i]
    if moved:
        s = (cfg >> 2) & 1
        ob0 = min(x[OB], 5.0)
        crossed = ob0 + k >= 6
        ob = (ob0 + k) % 6 if k > 0 else x[OB]
        v[OB] = ob
        v[LB] = min(x[LB] + k, 119.0)
        v[SCORE] = x[SCORE] + r
        v[WKTS] = x[WKTS] + nw
        v[LEFT] = max(x[LEFT] - k, 1.0)
        if x[INNS] > 0:
            v[NEED] = x[NEED] - r
            v[RR] = 6 * v[NEED] / v[LEFT]
        a6 = max(6 - k, 0) / 6
        a12 = (12 - k) / 12
        v[R6] = x[R6] * a6 + r
        v[R12] = x[R12] * a12 + r
        v[W6] = x[W6] * a6 + nw
        v[W12] = x[W12] * a12 + nw
        for side in range(2):
            p = s if side == 0 else 1 - s          # crease place; place 0 began as striker
            isnew = (cfg >> p) & 1
            face = SF if p == 0 else NF
            runs = SR if p == 0 else NR
            d6 = SB6 if p == 0 else NB6
            tf = SF if side == 0 else NF
            tr = SR if side == 0 else NR
            tb = SBR if side == 0 else NBR
            to = SBO if side == 0 else NBO
            t6 = SB6 if side == 0 else NB6
            bf, br, bd = a[p], a[2 + p], a[4 + p]
            b6 = r6 = d6v = 0.0
            if isnew:
                v[tf] = bf; v[tr] = br; v[tb] = new[0]; v[to] = new[1]
            else:
                v[tf] = x[face] + bf
                v[tr] = x[runs] + br
                v[tb] = x[SBR if p == 0 else NBR]; v[to] = x[SBO if p == 0 else NBO]
                b6, r6, d6v = x[d6], x[d6 + 1], x[d6 + 2]
            keep = max(min(b6, 6.0 - bf), 0.0) / max(b6, 1.0)
            share = min(1.0, 6.0 / max(bf, 1.0))
            v[t6] = min(b6 + bf, 6.0)
            v[t6 + 1] = r6 * keep + br * share
            v[t6 + 2] = d6v * keep + bd * share
        v[SINCE] = a[ASINCE]
        if nw > 0:
            v[NBU] = 0
        v[SKNOWN] = 1
        v[DOT6] = x[DOT6] * a6 + a[ADOT]; v[DOT12] = x[DOT12] * a12 + a[ADOT]
        v[BND6] = x[BND6] * a6 + a[ABND]; v[BND12] = x[BND12] * a12 + a[ABND]
        v[EXT6] = x[EXT6] * a6 + a[AEXT]; v[EXT12] = x[EXT12] * a12 + a[AEXT]
        v[LASTR] = a[ALR]; v[LASTW] = a[ALW]; v[OVR] = a[AOVR]
        phase = 0 if v[LB] < 36 else (1 if v[LB] < 90 else 2)
        if crossed:                                  # next bowler unknown: the average one
            for i in range(4):
                v[BR + i] = avg[phase, BR + i]
            v[MR] = avg[3, MR]; v[MO] = avg[3, MO]; v[SPR] = 0; v[SPO] = 0
            v[BEGUN] = 1.0 if ob > 0 else 0.0
            v[NAVG] = 1.0 if ob > 0 else avg[phase, NAVG]
            v[SPELLV] = 0                            # at an over start the table has 0 balls; mid-over, an average bowler
            v[SPELLB] = avg[3, SPELLB] / max(avg[3, BEGUN], .01) if ob > 0 else 0.0
        else:
            if x[BEGUN] < 0.5 and ob > 0:
                v[BEGUN] = 1; v[NAVG] = 1; v[MR] = avg[3, MR]; v[MO] = avg[3, MO]
            if x[BEGUN] > 0.5:
                sur = x[SPELLV] * (x[SPELLB] + 24) + r - k * (1.35 + x[BR])
                v[SPELLB] = x[SPELLB] + k
                v[SPELLV] = sur / (v[SPELLB] + 24)
    v[FH] = (cfg >> 3) & 1
    for i in range(NCOL):
        v[i] *= use[i]


@njit(cache=False)
def group_probs(v, f, W, fhm, fh, p):
    feats(v, f)
    for c in range(NG):
        p[c] = 0.0
    for i in range(NFEAT):
        fi = f[i]
        if fi != 0.0:
            for c in range(NG):
                p[c] += fi * W[i, c]
    top = p.max()
    for c in range(NG):
        p[c] = np.exp(p[c] - top)
    if fh:                                           # free hit: only run outs can dismiss
        p[6] *= fhm
        p[14] *= fhm
    tot = p.sum()
    for c in range(NG):
        p[c] /= tot


@njit(cache=False)
def after_wicket(cfg, s, V, j):
    """The man at one place goes and a new one takes it. Who faces next depends on whether they crossed."""
    gone = s if V[j, 9] == 0 else 1 - s
    faces = gone if V[j, 10] == 0 else 1 - gone
    return (cfg | (1 << gone)) & ~4 | (faces << 2)


@njit(cache=False)
def step(a, n, V, j, s, wk, over_end):
    """Accumulators after variant j, striker at place s (n = new array)."""
    t, wide, bat = V[j, 2], V[j, 4], V[j, 7]
    for i in range(NACC):
        n[i] = a[i]
    if wide == 0:
        n[s] += 1
        if bat == 0:
            n[4 + s] += 1
    n[2 + s] += bat
    if t == 0:
        n[ADOT] += 1
    if bat == 4 or bat == 6:
        n[ABND] += 1
    n[AEXT] += t - bat
    n[ASINCE] += V[j, 3]
    n[ALR] = t
    n[ALW] = wk
    n[AOVR] += t
    if wk:
        g = s if V[j, 9] == 0 else 1 - s
        n[g] = 0; n[2 + g] = 0; n[4 + g] = 0; n[ASINCE] = 0
    if over_end:
        n[AOVR] = 0


@njit(cache=False)
def chain_one(x, W, V, fhm, avg, new, use, target, out, ov):
    """Ten-box chances (out[:10]) and runs chances (out[10:]) for one row. target 0 six, 1 rest of over.
    With target 0 the same pass also fills ov with the rest-of-over answer (the over ends first)."""
    hover = int(min(max(1, 6 - int(min(x[OB], 5.0))), max(x[LEFT], 1.0)))
    for i in range(ov.size):
        ov[i] = 0.0
    horizon = 6 if target == 0 else max(1, 6 - int(min(x[OB], 5.0)))
    nballs = int(min(horizon, max(x[LEFT], 1.0)))
    chase = x[INNS] > 0
    need = x[NEED]
    wk0 = int(x[WKTS])
    lb0 = int(x[LB])
    ob0 = int(min(x[OB], 5.0))
    mass = np.zeros((7, RCAP, 4, 16))
    acc = np.zeros((7, RCAP, 4, 16, NACC))
    start = 8 if x[FH] > 0 else 0
    mass[0, 0, 0, start] = 1.0
    acc[0, 0, 0, start, ASINCE] = x[SINCE]
    acc[0, 0, 0, start, ALR] = x[LASTR]
    acc[0, 0, 0, start, ALW] = x[LASTW]
    acc[0, 0, 0, start, AOVR] = x[OVR]
    for i in range(out.size):
        out[i] = 0.0
    v = np.zeros(NCOL)
    f = np.zeros(NFEAT)
    p = np.zeros(NG)
    a = np.zeros(NACC)
    na = np.zeros(NACC)
    nv = V.shape[0]
    for k in range(nballs):
        for r in range(RCAP):
            for nw in range(4):
                for cfg in range(16):
                    m = mass[k, r, nw, cfg]
                    if m <= 0:
                        continue
                    for i in range(NACC):
                        a[i] = acc[k, r, nw, cfg, i] / m
                        near = np.round(a[i])     # added after the exam: a mean of 6 can come out as 5.999999999999999
                        if abs(a[i] - near) < 1e-9:
                            a[i] = near
                    virtual(x, v, k, r, nw, cfg, a, k > 0 or r > 0, avg, new, use)
                    fh = (cfg >> 3) & 1
                    group_probs(v, f, W, fhm, fh, p)
                    if r == RCAP - 1:                # capped: an illegal ball would loop on itself
                        tot = 0.0
                        for c in range(8):
                            tot += p[c]
                        for c in range(NG):
                            p[c] = p[c] / tot if c < 8 else 0.0
                    s = (cfg >> 2) & 1
                    for j in range(nv):
                        pm = m * p[int(V[j, 0])] * V[j, 1]
                        if pm <= 0:
                            continue
                        legal = int(V[j, 3])
                        wk = int(V[j, 6])
                        r2 = min(r + int(V[j, 2]), RCAP - 1)
                        k2 = k + legal
                        nw2 = min(nw + wk, 3)
                        over_end = legal == 1 and (ob0 + k2) % 6 == 0
                        done = k2 >= nballs or lb0 + k2 >= 120 or wk0 + nw + wk >= 10 or (chase and r2 >= need)
                        if (legal == 1 and k2 == hover) or (done and k2 < hover):
                            box = 0 if r2 < 4 else (1 if r2 < 7 else (2 if r2 < 10 else (3 if r2 < 15 else 4)))
                            ov[box + (5 if nw2 > 0 else 0)] += pm
                            ov[10 + r2] += pm
                        if done:
                            box = 0 if r2 < 4 else (1 if r2 < 7 else (2 if r2 < 10 else (3 if r2 < 15 else 4)))
                            out[box + (5 if nw2 > 0 else 0)] += pm
                            out[10 + r2] += pm
                            continue
                        cfg2 = cfg & 7
                        if wk:
                            cfg2 = after_wicket(cfg2, s, V, j)
                        elif int(V[j, 8]) % 2 == 1:
                            cfg2 ^= 4
                        if over_end:
                            cfg2 ^= 4
                        if V[j, 5] > 0 or (V[j, 4] > 0 and fh):
                            cfg2 |= 8
                        step(a, na, V, j, s, wk, over_end)
                        mass[k2, r2, nw2, cfg2] += pm
                        for i in range(NACC):
                            acc[k2, r2, nw2, cfg2, i] += pm * na[i]
    finish(out)
    finish(ov)


@njit(cache=False)
def finish(out):
    tot = 0.0
    for i in range(10):
        out[i] += 1e-7
        tot += out[i]
    for i in range(10):
        out[i] /= tot


@njit(cache=False, parallel=True)
def chain_all(X, W, V, fhm, avg, new, use, target):
    out = np.zeros((X.shape[0], 10 + RCAP))
    ov = np.zeros((X.shape[0], 10 + RCAP))
    for n in prange(X.shape[0]):
        chain_one(X[n], W, V, fhm, avg, new, use, target, out[n], ov[n])
    return out, ov


@njit(cache=False)
def simulate(x, W, V, fhm, avg, new, use, target, draws, seed):
    """The same rules with every accumulator kept exactly per path. For checking chain_one only."""
    np.random.seed(seed)
    horizon = 6 if target == 0 else max(1, 6 - int(min(x[OB], 5.0)))
    nballs = int(min(horizon, max(x[LEFT], 1.0)))
    ob0 = int(min(x[OB], 5.0))
    out = np.zeros(10)
    v = np.zeros(NCOL)
    f = np.zeros(NFEAT)
    p = np.zeros(NG)
    first = np.zeros(NG)
    a = np.zeros(NACC)
    na = np.zeros(NACC)
    for d in range(draws):
        k = r = nw = 0
        cfg = 8 if x[FH] > 0 else 0
        for i in range(NACC):
            a[i] = 0
        a[ASINCE] = x[SINCE]; a[ALR] = x[LASTR]; a[ALW] = x[LASTW]; a[AOVR] = x[OVR]
        t = 0
        while True:
            fh = (cfg >> 3) & 1
            if t == 0 and d > 0:
                for c in range(NG):
                    p[c] = first[c]
            else:
                virtual(x, v, k, r, nw, cfg, a, t > 0, avg, new, use)
                group_probs(v, f, W, fhm, fh, p)
                if t == 0:
                    for c in range(NG):
                        first[c] = p[c]
            top = 16
            if r >= RCAP - 1:
                top = 8
            tot = 0.0
            for c in range(top):
                tot += p[c]
            u = np.random.random() * tot
            g = 0
            acu = p[0]
            while acu < u and g < top - 1:
                g += 1
                acu += p[g]
            u = np.random.random()
            j = -1
            acu = 0.0
            for i in range(V.shape[0]):
                if int(V[i, 0]) == g:
                    j = i
                    acu += V[i, 1]
                    if acu >= u:
                        break
            s = (cfg >> 2) & 1
            legal = int(V[j, 3])
            wk = int(V[j, 6])
            r = min(r + int(V[j, 2]), RCAP - 1)
            k += legal
            over_end = legal == 1 and (ob0 + k) % 6 == 0
            step(a, na, V, j, s, wk, over_end)
            for i in range(NACC):
                a[i] = na[i]
            if wk:
                nw = min(nw + 1, 3)
                cfg = after_wicket(cfg, s, V, j)
            elif int(V[j, 8]) % 2 == 1:
                cfg ^= 4
            if over_end:
                cfg ^= 4
            if V[j, 5] > 0 or (V[j, 4] > 0 and fh):
                cfg |= 8
            else:
                cfg &= 7
            t += 1
            if k >= nballs or x[LB] + k >= 120 or x[WKTS] + nw >= 10 or (x[INNS] > 0 and r >= x[NEED]):
                break
        box = 0 if r < 4 else (1 if r < 7 else (2 if r < 10 else (3 if r < 15 else 4)))
        out[box + (5 if nw > 0 else 0)] += 1
    return out / draws


def _ordered(X, cols):
    return np.ascontiguousarray(np.asarray(X, np.float64)[:, [list(cols).index(c) for c in COLS]])


YCOLS = ["runs6", "wkts6", "balls6_available", "runs_over_rest", "wkts_over_rest", "next_ball_runs_total",
         "next_ball_batter_runs", "next_ball_legal", "next_ball_wide", "next_ball_noball", "next_ball_wicket"]
LAM = 30.0


def fit(X, Y, ids, cols, use, lam=LAM, ycols=YCOLS):
    X = _ordered(X, cols)
    mask = np.array([c in set(use) for c in COLS], float)
    avg = np.tile(X.mean(0), (4, 1))
    begin = X[:, BEGUN] == 0
    for ph, (lo, hi) in enumerate(((0, 36), (36, 90), (90, 121))):
        avg[ph] = X[begin & (X[:, LB] >= lo) & (X[:, LB] < hi)].mean(0)
    unknown = X[:, SKNOWN] == 0
    new = np.array([np.median(X[unknown, SBR]), np.median(X[unknown, SBO])])
    c = classes(Y, ycols)
    F = design(X * mask)
    W = fit_logit(F, c, lam)
    free = X[:, FH] > 0              # multiplier on bowler's wickets for a free hit: seen / said, lightly shrunk
    z = F[free] @ W
    z = np.exp(z - z.max(1, keepdims=True))
    said = (z / z.sum(1, keepdims=True))[:, 6].sum()
    fhm = float((np.sum(c[free] == 6) + 0.5) / (said + 0.5))
    return dict(W=W, V=variants(Y, ycols), fhm=fhm, avg=avg, new=new, mask=mask)


def run_outs(model, seen):
    """The model with each way a wicket falls split by who is out and who faces next. `seen` counts them: (runs, legal, wide, no-ball) ->
    {(partner out, survivor faces): n}, from judge/six_runout.py. Rules: "Run-outs" in docs/research/next-six.md."""
    rows = []
    for v in model["V"]:
        ways = seen.get(tuple(int(x) for x in v[2:6])) if v[6] else None
        ways = ways or {(0, 0): 1}
        for (partner, stays), n in sorted(ways.items()):
            rows.append([v[0], v[1] * n / sum(ways.values()), *v[2:9], partner, stays])
    return dict(model, V=np.array(rows, float))


def _both(model, X, cols, target=0):
    V = model["V"]
    if V.shape[1] == 9:               # not split: the striker is out and the new man faces
        V = np.hstack([V, np.zeros((len(V), 2))])
    numba.set_num_threads(2)          # two threads; each row is independent, so the result does not change
    return chain_all(_ordered(X, cols), model["W"], V, model["fhm"], model["avg"], model["new"], model["mask"], target)


def _run(model, X, cols, target):
    return _both(model, X, cols, {"six": 0, "over": 1}[target])[0]


def predict_both(model, X, cols):
    """(six, over) at once, one pass."""
    six, over = _both(model, X, cols)
    return six[:, :10], over[:, :10]


def predict(model, X, cols, target="six"):
    return _run(model, X, cols, target)[:, :10]


def runs_pmf(model, X, cols, target="six"):
    P = _run(model, X, cols, target)[:, 10:]
    return P / P.sum(1, keepdims=True)


def one_ball(model, X, cols):
    """One-ball chances of the 16 groups at the row's own state."""
    X = _ordered(X, cols)
    z = design(X * model["mask"]) @ model["W"]
    z = np.exp(z - z.max(1, keepdims=True))
    free = X[:, FH] > 0
    z[np.ix_(free, [6, 14])] *= model["fhm"]
    return z / z.sum(1, keepdims=True)
