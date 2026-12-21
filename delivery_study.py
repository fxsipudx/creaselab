import argparse, glob, json, os
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from cricket import load
from delivery_data import dataset
from delivery_report import summarize
from study_io import sha256


def design(rows):
    n = len(rows)
    x = np.empty((n, 89), dtype=np.float64)
    for i, r in enumerate(rows):
        x[i, :11] = r["context"]
        x[i, 11:23] = r["batvec"]
        x[i, 23:35] = r["bowlvec"]
        s = np.asarray(r["style"], dtype=np.float64)
        x[i, 35:44] = s
        x[i, 44:53] = np.asarray(r["pair"], dtype=np.float64) - s
    x[:, 53:89] = np.einsum("ij,ik->ijk", x[:, 17:23], x[:, 29:35]).reshape(n, 36)
    return {
        "ability": x[:, :35],
        "style": x[:, :44],
        "history": x[:, :53],
        "interaction": x,
    }


def fitted(x, train, y):
    scaler = StandardScaler().fit(x[train])
    clf = LogisticRegression(
        C=0.01, max_iter=300, solver="lbfgs", multi_class="multinomial"
    )
    clf.fit(scaler.transform(x[train]), y[train])
    return scaler, clf


def probabilities(x, train, test, y):
    scaler, clf = fitted(x, train, y)
    p = np.zeros((len(test), 6), dtype=np.float64)
    p[:, clf.classes_] = clf.predict_proba(scaler.transform(x[test]))
    return p


def losses(x, train, test, y):
    p = probabilities(x, train, test, y)
    return -np.log(p[np.arange(len(test)), y[test]])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="delivery-results")
    out = parser.parse_args().out
    os.makedirs(out, exist_ok=False)
    rows = list(dataset(load("ipl_json.zip")))
    for row in rows:
        assert row["through"] < row["date"]
    years = np.array([int(str(r["date"])[:4]) for r in rows])
    y = np.array([r["y"] for r in rows], dtype=np.int16)
    unseen = np.array([r["unseen"] for r in rows], dtype=bool)
    results = []
    with threadpool_limits(limits=2):
        mats = design(rows)
        for row in rows:
            for k in ("context", "batvec", "bowlvec", "style", "pair"):
                row.pop(k)
        names = list(mats)
        for year in range(2018, 2027):
            test = np.flatnonzero(years == year)
            train = np.flatnonzero((years >= year - 6) & (years < year))
            if len(test) == 0 or len(train) == 0:
                continue
            print(f"year {year}: train={len(train)} test={len(test)}")
            keys = []
            order = []
            grouped = {}
            for idx in test:
                row = rows[idx]
                key = (str(row["date"]), row["id"])
                keys.append(key)
                if key not in grouped:
                    order.append(key)
                    grouped[key] = {
                        s: [0, {m: 0.0 for m in names}] for s in ("all", "unseen")
                    }
                grouped[key]["all"][0] += 1
                if unseen[idx]:
                    grouped[key]["unseen"][0] += 1
            for name in names:
                loss = losses(mats[name], train, test, y)
                print(f"year {year} {name} done")
                for j, key in enumerate(keys):
                    grouped[key]["all"][1][name] += float(loss[j])
                    if unseen[test[j]]:
                        grouped[key]["unseen"][1][name] += float(loss[j])
            for key in order:
                for subset in ("all", "unseen"):
                    n, loss = grouped[key][subset]
                    results.append(
                        {
                            "date": key[0],
                            "id": key[1],
                            "subset": subset,
                            "n": n,
                            "loss": loss,
                        }
                    )
    with open(os.path.join(out, "rows.json"), "w") as f:
        json.dump(results, f, separators=(",", ":"))
    with open(os.path.join(out, "metrics.json"), "w") as f:
        json.dump(summarize(results), f, indent=2, sort_keys=True)
    files = sorted(glob.glob("*.py")) + ["ipl_json.zip", "player_meta.csv"]
    manifest = {path: sha256(path) for path in files}
    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
    print(f"wrote {len(results)} rows to {out}")


if __name__ == "__main__":
    main()
