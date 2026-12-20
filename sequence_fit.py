import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression


def score(rows, x, year):
    blocks = {
        "A": "A",
        "B": "AB",
        "C": "ABC",
        "D": "ABCD",
        "E": "ABCDE",
        "unordered": "ABU",
        "outcomes": "ABO",
    }
    earlier = [i for i, r in enumerate(rows) if r["year"] < year]
    vectorizer = DictVectorizer(sparse=True).fit(x[i] for i in earlier)
    X = vectorizer.transform(x)
    columns = {
        name: np.array(
            [j for j, f in enumerate(vectorizer.feature_names_) if f[0] in keys],
            dtype=int,
        )
        for name, keys in blocks.items()
    }

    def losses_for(model, Z, labels):
        logp = model.predict_log_proba(Z)
        class_index = {c: j for j, c in enumerate(model.classes_)}
        return np.array([-logp[i, class_index[y]] for i, y in enumerate(labels)])

    answer = []
    for target in ("length", "line", "variation"):
        train = [i for i in earlier if rows[i]["targets"].get(target)]
        test = [
            i
            for i, r in enumerate(rows)
            if r["year"] == year and r["targets"].get(target)
        ]
        if not test:
            continue
        ytrain = [rows[i]["targets"][target] for i in train]
        ytest = [rows[i]["targets"][target] for i in test]
        if set(ytest) - set(ytrain):
            raise ValueError("test labels must be known classes")
        groups = {}
        for pos, i in enumerate(test):
            groups.setdefault(rows[i]["id"], []).append(pos)
        losses = {}
        for name, ind in columns.items():
            clf = LogisticRegression(
                C=0.1, solver="lbfgs", max_iter=4000, multi_class="multinomial"
            )
            clf.fit(X[train][:, ind], ytrain)
            losses[name] = losses_for(clf, X[test][:, ind], ytest)
        counts = {y: 1.0 for y in set(ytrain)}
        for y in ytrain:
            counts[y] += 1.0
        denominator = len(ytrain) + len(counts)
        losses["pooled"] = np.array([-np.log(counts[y] / denominator) for y in ytest])
        for match_id, positions in groups.items():
            answer.append(
                {
                    "year": year,
                    "id": match_id,
                    "target": target,
                    "n": len(positions),
                    "loss": {
                        name: float(values[positions].sum())
                        for name, values in losses.items()
                    },
                }
            )
    return answer
