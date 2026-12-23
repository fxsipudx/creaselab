"""The next-six-balls brain as plain numbers for website/js/six.js, and cases to check it against.

    PYTHONPATH=.:judge OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 .venv/bin/python -B -m companion.six_model

Fits judge/six_chain.py and judge/six_direct.py once on every season, and averages them as judge/six_end.py does. Nothing is scored.
Direct's numbers are rounded; the test on the page allows .0001 on any of the ten chances.
"""

import json
import pickle

import numpy as np

import six_chain
import six_direct
import six_end
import six_runout
from companion.six import ROOT

DEAD = slice(89, 116)  # chain features of block D: always zero under the mask


def fit(T):
    b = T["blocks"]
    use = b["A"] + b["B"] + b["C"]
    assert len(use) == len(set(use)) == 37
    X, Y, ids, cols = T["X"], T["Y"], T["ids"], T["cols"]
    print("rows", len(X), "columns", len(cols), flush=True)
    model = dict(use=use, cols=list(cols))
    model["chain"] = six_chain.run_outs(six_chain.fit(X, Y, ids, cols, use), six_runout.count(9999))
    print("chain fitted", flush=True)
    for target in ("six", "over"):
        model[target] = six_direct.fit(X, Y, ids, cols, use, target=target)
        print(target, "direct fitted", flush=True)
    return model


def short(x, digits):
    """A float as the shortest JS literal with `digits` significant digits (None: exact)."""
    x = float(x)
    if x == 0:
        return "0"
    s = repr(x) if digits is None else "%.*g" % (digits, x)
    if "e" in s:
        m, e = s.split("e")
        s = (m.rstrip("0").rstrip(".") if "." in m else m) + "e" + str(int(e))
    elif "." in s:
        s = s.rstrip("0").rstrip(".")
    if s.startswith("0."):
        s = s[1:]
    elif s.startswith("-0."):
        s = "-" + s[2:]
    return s


def threshold(t):
    """The shortest literal that splits every float32 input exactly as t does.
    sklearn widens the float32 row to float64 and tests value <= t."""
    lo = np.float32(t)
    if float(lo) > t:
        lo = np.nextafter(lo, np.float32(-np.inf))
    hi = np.nextafter(lo, np.float32(np.inf))
    lo, hi = float(lo), float(hi)
    for d in range(1, 18):
        for c in ("%.*g" % (d, t), "%.*g" % (d, lo), "%.*g" % (d, (lo + hi) / 2)):
            if lo <= float(c) < hi:
                return short(float(c), None)
    raise AssertionError(t)


def arr(values):
    return "[" + ",".join(values) + "]"


def nums(a, digits):
    return arr(short(v, digits) for v in np.asarray(a, float).ravel())


def obj(**kw):
    return "{" + ",".join(f"{k}:{v}" for k, v in kw.items()) + "}"


def chain_js(c):
    W = c["W"]
    assert np.all(W[DEAD] == 0), "block D weights should be exactly zero"
    keep = np.r_[0:DEAD.start, DEAD.stop:six_chain.NFEAT]
    V = c["V"]
    rows = []
    for g, share, t, legal, wide, nb, wk, bat, ran, partner, stays in V:
        rows.append((int(g), t, legal, wide, nb, wk, bat, ran, share, partner, stays))
    assert all(r[1] >= 1 for r in rows if not r[2]), "an illegal ball always scores"
    # share and mean batter runs are ratios of small integers: kept at full precision
    Vjs = arr(arr([str(r[0]), str(int(r[1])), str(int(r[2])), str(int(r[3])), str(int(r[4])), str(int(r[5])),
                   short(r[6], None), str(int(r[7])), short(r[8], None), str(int(r[9])), str(int(r[10]))]) for r in rows)
    C = six_chain
    avg = c["avg"]
    phase = arr(nums(avg[p, [C.BR, C.BO, C.BRM, C.BOM, C.NAVG]], None) for p in range(3))
    return obj(W=nums(W[keep], None), V=Vjs, fhm=short(c["fhm"], None), phase=phase,
               all=nums(avg[3, [C.MR, C.MO]], None), fresh=nums(c["new"], None))


def direct_js(m):
    lin, mu, sd = m["lin"]["m"], m["lin"]["mu"], m["lin"]["sd"]
    w = lin.coef_ / sd                       # standardising folded into the weights
    b = lin.intercept_ - (w * mu).sum(1)
    t = m["trees"]
    assert len(t._predictors[0]) == len(t.classes_) > 2
    count, feat, val, miss = [], [], [], []
    for it in t._predictors:
        for p in it:
            n = p.nodes
            count.append(len(n))
            # nodes are in preorder: the left child is the next one, the right child follows the left subtree
            def size(i):
                if n["is_leaf"][i]:
                    return 1
                assert n["left"][i] == i + 1 and not n["is_categorical"][i]
                left = size(i + 1)
                assert n["right"][i] == i + 1 + left
                return 1 + left + size(i + 1 + left)
            assert size(0) == len(n)
            for node in n:
                if node["is_leaf"]:
                    feat.append("-1")
                    val.append(short(node["value"], 4))
                else:
                    feat.append(str(int(node["feature_idx"])))
                    val.append(threshold(float(node["num_threshold"])))
                    miss.append("1" if node["missing_go_to_left"] else "0")
    return obj(lin=obj(classes=nums(lin.classes_, None), b=nums(b, 9), w=nums(w, 6)),
               trees=obj(classes=nums(t.classes_, None), base=nums(t._baseline_prediction, None),
                         size=arr(map(str, count)), f=arr(feat), v=arr(val), miss='"' + "".join(miss) + '"'))


def predict(model, rows):
    X = np.zeros((len(rows), len(COLS)))  # block D stays zero: the model may not read it
    for j, c in enumerate(COLS):
        if c in set(USE):
            X[:, j] = [r[c] for r in rows]
    out = {t: six_end.brain(model, X, t) for t in ("six", "over")}
    out["ball"] = next_ball(model, X)
    return out


def next_ball(model, X):
    """The 16 group chances at the chain's first state: the row masked, its own free hit."""
    c = model["chain"]
    V = six_chain._ordered(X, COLS)
    f, p = np.zeros(six_chain.NFEAT), np.zeros(six_chain.NG)
    out = np.zeros((len(X), six_chain.NG))
    for n in range(len(X)):
        fh = int(V[n, six_chain.FH] > 0)
        v = V[n].copy()
        v[six_chain.FH] = fh
        v *= c["mask"]
        six_chain.group_probs(v, f, c["W"], c["fhm"], fh, p)
        out[n] = p
    return out


def num(v):
    v = float(v)
    return int(v) if v == int(v) else v


rng = np.random.default_rng(int(20261223))


def real(pool):
    return {c: num(v) for c, v in zip(NAMES, REAL[rng.choice(pool)])}


def place(r, over, ob):
    """Put row r at `ob` legal balls of over `over`, keeping the derived columns consistent."""
    r["over_balls"] = ob
    r["legal_bowled"] = 6 * over + min(ob, 6)
    r["legal_left"] = max(1, 6 * (20 - over) - ob)
    chase(r, r["innings"], r["runs_needed"] or int(rng.integers(1, 120)))
    return r


def chase(r, innings, need):
    r["innings"] = innings
    r["runs_needed"] = need if innings else 0
    r["req_rate"] = 6 * need / r["legal_left"] if innings else 0


def random_row(pool):
    """A real row, or one pushed about: any state, any value in range, not only float32 ones."""
    r = real(pool)
    if rng.random() < 0.5:
        return r
    r["league"] = int(rng.integers(2))
    r["innings"] = int(rng.integers(2))
    ob = int(rng.choice(7, p=[.17, .16, .16, .16, .16, .16, .03]))
    place(r, int(rng.integers(20)), ob)
    if r["innings"]:
        chase(r, 1, int(rng.integers(1, 40 if rng.random() < 0.5 else 240)))
    r["score"] = int(rng.integers(0, 250))
    r["wickets"] = int(rng.integers(10))
    r["free_hit"] = int(rng.random() < 0.15)
    r["par"] = float(rng.uniform(135, 200))
    for c, hi in (("runs_l6", 30), ("runs_l12", 50), ("wkts_l6", 4), ("wkts_l12", 5), ("str_faced", 70), ("str_runs", 130),
                  ("non_faced", 70), ("non_runs", 130), ("since_wkt", 70), ("bowlers_averaged", 7)):
        r[c] = int(rng.integers(0, hi))
    for c in ("new_batter_unknown", "striker_known", "partner_known", "over_begun"):
        r[c] = int(rng.integers(2))
    for c in NAMES[NAMES.index("str_bat_runs"):NAMES.index("over_begun")]:
        r[c] = float(r[c] + rng.normal(0, 0.02 if "out" in c else 0.15))
    return r


def hard():
    pool = np.flatnonzero(YEAR <= 2023)
    out = []

    def add(n, make):
        for i in range(n):
            r = real(pool)
            r["league"] = i % 2
            r["innings"] = (i // 2) % 2
            r["free_hit"] = 0
            make(r, i)
            out.append(r)

    add(30, lambda r, i: place(r, 19, 6 - (1 + (i // 4) % 5)))                  # 1 to 5 balls left
    def need(r, i):
        place(r, int(rng.integers(14, 20)), int(rng.integers(6)))
        chase(r, 1, 1 + i % 12)
    add(36, need)                                                                # runs needed 1 to 12
    def nine(r, i):
        place(r, int(rng.integers(8, 20)), int(rng.integers(6)))
        r["wickets"] = 9
    add(20, nine)
    def free(r, i):
        place(r, int(rng.integers(0, 20)), int(rng.integers(6)) if i % 5 else 5)
        r["free_hit"] = 1
    add(20, free)
    def first(r, i):
        r.update(score=0, wickets=0, runs_l6=0, wkts_l6=0, runs_l12=0, wkts_l12=0, str_faced=0, str_runs=0, non_faced=0,
                 non_runs=0, since_wkt=0, over_begun=0, striker_known=(i // 4) % 2, partner_known=(i // 4) % 2,
                 new_batter_unknown=1 - (i // 4) % 2, match_runs=0, match_out=0, special_runs=0, special_out=0)
        place(r, 0, 0)
        chase(r, r["innings"], int(rng.integers(120, 230)))
    add(16, first)
    def unknown(r, i):
        place(r, int(rng.integers(1, 20)), int(rng.integers(6)))
        r.update(striker_known=0, new_batter_unknown=1, str_faced=0, str_runs=0, str_bat_runs=float(model["chain"]["new"][0]),
                 str_bat_out=float(model["chain"]["new"][1]), since_wkt=0, wickets=max(r["wickets"], 1))
    add(20, unknown)
    def start(r, i):
        place(r, i % 20, 0)
        r.update(over_begun=0, match_runs=0, match_out=0, special_runs=0, special_out=0)
    add(20, start)
    def extras(r, i):
        place(r, int(rng.integers(0, 20)) if i % 4 else 19, 5 if i % 3 else 6)   # 6: a seventh legal ball
        r["over_begun"] = 1
    add(18, extras)
    return out


def main():
    global REAL, YEAR, USE, COLS, NAMES, model
    with open(ROOT / "leap-results/next6.pkl", "rb") as f:
        T = pickle.load(f)
    model = fit(T)
    (ROOT / "leap-results/next6-page.pkl").write_bytes(pickle.dumps(model))  # for the tilts in companion/six.py
    USE, COLS = model["use"], model["cols"]
    NAMES = [c for c in COLS if c in set(USE)]
    REAL, YEAR = T["X"][:, [COLS.index(c) for c in NAMES]].astype(np.float64), np.array([int(i[2]) for i in T["ids"]])
    p = model["six"]["params"]
    js = "var SIX=" + obj(mix=short(p["mix"], None), floor=short(six_direct.FLOOR, None), chain=chain_js(model["chain"]), six=direct_js(model["six"]), over=direct_js(model["over"])) + ";\n"
    rows = hard()
    rows += [random_row(np.flatnonzero(YEAR <= 2023)) for _ in range(300 - len(rows))]
    out = predict(model, rows)
    cases = [dict(x=r, **{k: [round(float(v), 9) for v in out[k][i]] for k in ("six", "over", "ball")}) for i, r in enumerate(rows)]
    vectors = "var SIX_VECTORS=" + json.dumps(cases, separators=(",", ":")) + ";\n"
    for path, text in (("website/data/six-model.js", js), ("website/test/six-vectors.js", vectors)):
        (ROOT / path).write_text(text)
        print(path, len(text) // 1024, "KB")


if __name__ == "__main__":
    main()
