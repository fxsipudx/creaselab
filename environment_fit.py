import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler


def evaluate(rows):
    def post(r, key):
        early = "early" in key
        x = np.asarray(r[key], dtype=float)
        nn = min(float(r["n"]), 36.0) if early else float(r["n"])
        if early and int(r["cut"]) in (3, 6):
            x = np.zeros_like(x)
        return x * nn / (nn + 60.0)

    out = []
    names = ("A", "B", "C", "D", "E", "placebo")
    for year in range(2023, 2027):
        train = [r for r in rows if int(r["year"]) < year]
        test = [r for r in rows if int(r["year"]) == year]
        if not train or not test:
            continue
        vec = DictVectorizer(sparse=False).fit([r["base"] for r in train])
        ytrain = np.asarray([r["target"] for r in train], dtype=float)

        def design(rs, name):
            z = []
            for r in rs:
                s = float(r["score"])
                w = float(r["wickets"])
                f = [float(r["year"]) - 2019.0, s, w, s * s, w * w]
                if name == "A":
                    f = f[:1]
                elif name == "C":
                    f += [float(r["delta"][0])]
                elif name == "D":
                    f += [float(x) for x in r["delta"]]
                elif name == "E":
                    f += post(r, "delta").tolist() + post(r, "early").tolist()
                elif name == "placebo":
                    f += post(r, "fake_delta").tolist() + post(r, "fake_early").tolist()
                z.append(f)
            base = vec.transform([r["base"] for r in rs])
            return np.hstack((base, np.asarray(z, dtype=float)))

        k = len(vec.feature_names_)
        pred = {}
        for name in names:
            xt = design(train, name)
            xv = design(test, name)
            sc = StandardScaler().fit(xt[:, k:])
            xt[:, k:] = sc.transform(xt[:, k:])
            xv[:, k:] = sc.transform(xv[:, k:])
            fit = Ridge(alpha=40.0, solver="lsqr", tol=1e-7).fit(xt, ytrain)
            pred[name] = fit.predict(xv)
        for i, r in enumerate(test):
            out.append(
                {
                    "id": r["id"],
                    "year": r["year"],
                    "cut": r["cut"],
                    "donor": r["donor_id"],
                    "actual": [float(x) for x in r["target"]],
                    "pred": {m: [float(x) for x in pred[m][i]] for m in names},
                }
            )
    return out
