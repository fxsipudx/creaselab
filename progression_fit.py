import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression

MODELS = {
    "base": "A",
    "first": "AI",
    "faced": "AIF",
    "runs": "AR",
    "watched": "AW",
    "other": "ARW",
    "full": "ARWIF",
    "curve": "ARWS",
    "player": "ARWSP",
}


def _features(row):
    _, _, base, bat_id, faced, watched, runs, _ = row
    f = float(faced)
    d = {"A:" + str(k): float(v) for k, v in base.items()}
    d.update(
        {
            "I:zero": float(faced == 0),
            "F:log": float(np.log1p(f)),
            "R:zero": float(runs == 0),
            "R:log": float(np.log1p(runs)),
            "W:log": float(np.log1p(watched)),
            "W:zero": float(watched == 0),
        }
    )
    for lo, hi in ((0, 1), (1, 5), (5, 15), (15, 30), (30, 60)):
        d[f"S:{lo}_{hi}"] = min(1.0, max(0.0, (f - lo) / (hi - lo)))
    d[f"P:{bat_id}"] = 0.25 * (min(f, 15.0) / 15.0 - 0.5)
    return d


def matrices(rows):
    vec = DictVectorizer(sparse=True)
    vec.fit(_features(r) for r in rows if r[1] < 2023)
    X = vec.transform(_features(r) for r in rows).tocsr()
    names = np.array([n[0] for n in vec.feature_names_])
    y = np.array([r[7] for r in rows], dtype=int)
    years = np.array([r[1] for r in rows], dtype=int)
    return X, names, y, years


def predict(X, names, y, years, blocks):
    train = years < 2023
    test = years >= 2023
    cols = np.isin(names, list(blocks))
    if not np.array_equal(np.unique(y[train]), np.arange(5)):
        raise ValueError("training classes must be exactly 0..4")
    clf = LogisticRegression(
        C=0.1, solver="lbfgs", max_iter=2500, multi_class="multinomial"
    )
    clf.fit(X[train][:, cols], y[train])
    if not np.array_equal(clf.classes_, np.arange(5)):
        raise ValueError("model classes must be exactly 0..4")
    return clf.predict_proba(X[test][:, cols])


def _binary_loss(p, z):
    p = np.clip(p, 1e-15, 1.0 - 1e-15)
    return -np.where(z, np.log(p), np.log1p(-p))


def evaluate(rows):
    X, names, y, years = matrices(rows)
    test = np.flatnonzero(years >= 2023)
    keys = np.array([rows[i][0] for i in test])
    uniq, first, inv = np.unique(keys, return_inverse=True, return_index=True)
    n = np.bincount(inv, minlength=len(uniq))
    yt = y[test]
    loss, boundary, wicket = {}, {}, {}
    for model, blocks in MODELS.items():
        print(model, flush=True)
        p = np.clip(predict(X, names, y, years, blocks), 1e-15, 1.0)
        ll = -np.log(p[np.arange(len(yt)), yt])
        loss[model] = np.bincount(inv, weights=ll, minlength=len(uniq))
        boundary[model] = np.bincount(
            inv, weights=_binary_loss(p[:, 2], yt == 2), minlength=len(uniq)
        )
        wicket[model] = np.bincount(
            inv, weights=_binary_loss(p[:, 3], yt == 3), minlength=len(uniq)
        )
    out = []
    for i in range(len(uniq)):
        src = rows[test[first[i]]]
        out.append(
            {
                "id": src[0],
                "year": int(src[1]),
                "n": int(n[i]),
                "loss": {m: float(v[i]) for m, v in loss.items()},
                "boundary": {m: float(v[i]) for m, v in boundary.items()},
                "wicket": {m: float(v[i]) for m, v in wicket.items()},
            }
        )
    return out
