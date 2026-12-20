import argparse, glob, hashlib, json, os
from datetime import date
from threadpoolctl import threadpool_limits
from cricket import load
from innings_data import replay
from innings_model import predict
from innings_report import summarize

DROP = {"y", "score", "w1", "w2", "eligible"}
POSTS = ("backtest/post_predictions.json", "holdout/post_predictions.json")
SIMS = "chase-results/predictions.json"


def day(x):
    return date.fromisoformat(str(x)[:10])


def year(r):
    return day(r["date"]).year


def clean(r):
    return {k: v for k, v in r.items() if k not in DROP}


def load_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def load_list(p):
    x = load_json(p)
    if not isinstance(x, list):
        raise TypeError(p + " must be a JSON list")
    return x


def dump_json(p, x):
    with open(p, "x", encoding="utf-8") as f:
        json.dump(x, f, indent=2, sort_keys=True)
        f.write("\n")


def check_row(r):
    miss = [k for k in ("id", "date", "teams", "y", "through") if k not in r]
    if miss:
        raise ValueError("row missing " + ",".join(miss))
    if r["through"] >= r["date"]:
        raise ValueError("through must precede date")


def index(rows, name):
    out = {}
    for x in rows:
        if "id" not in x:
            raise ValueError(name + " row missing id")
        if x["id"] in out:
            raise ValueError(name + " duplicate id " + str(x["id"]))
        out[x["id"]] = x
    return out


def match(r, x, name):
    check_row(x)
    bad = [k for k in ("date", "teams", "y") if k not in x or x[k] != r[k]]
    if bad:
        raise ValueError(name + " mismatch " + ",".join(bad) + " for " + str(r["id"]))


def need(tab, r, name):
    if r["id"] not in tab:
        raise ValueError(name + " missing id " + str(r["id"]))
    return tab[r["id"]]


def attach(r, f, posts, sims):
    p, s = need(posts, r, "post"), need(sims, r, "simulation")
    match(r, p, "post")
    match(r, s, "simulation")
    pp = p["probs"]
    z = dict(r)
    z["forecast"] = f
    z["probs"] = {
        "normal": f["normal"],
        "quantile": f["quantile"],
        "coin": 0.5,
        "transfer": pp["trees"] if "trees" in pp else pp["tree"],
        "adjusted": pp["adjusted"],
        "simulation": s["probs"]["chase"],
    }
    z["sim_mean"] = s["innings"]["transfer"]["mean"]
    return z


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def manifest():
    names = (
        glob.glob("innings*.py")
        + ["cricket.py", "venue.py", "metrics.py", "ipl_json.zip"]
        + list(POSTS)
        + [SIMS]
    )
    return {p: sha(p) for p in sorted(set(names))}


def backtest(rows):
    index(rows, "row")
    for r in rows:
        check_row(r)
    posts = index(load_list(POSTS[0]) + load_list(POSTS[1]), "post")
    sims = index(load_list(SIMS), "simulation")
    out = []
    for y in range(2018, 2027):
        train = [dict(r) for r in rows if year(r) < y]
        test = [r for r in rows if year(r) == y]
        if not test:
            continue
        fs = predict(train, [clean(r) for r in test])
        if len(fs) != len(test):
            raise ValueError("forecast count mismatch")
        out.extend(attach(r, f, posts, sims) for r, f in zip(test, fs))
    return out


def fixture_row(rows, t):
    if day(t["through"]) >= day(t["date"]):
        raise ValueError("through must precede date")
    train = [dict(r) for r in rows if year(r) < year(t)]
    fs = predict(train, [clean(t)])
    if len(fs) != 1:
        raise ValueError("forecast count mismatch")
    z = dict(t)
    z["forecast"] = fs[0]
    return z


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture")
    ap.add_argument("--out", default="innings-results")
    a = ap.parse_args()
    fx = load_json(a.fixture) if a.fixture else None
    rows, target = replay(load("ipl_json.zip"), fx)
    if a.fixture:
        print(json.dumps(fixture_row(rows, target), sort_keys=True))
        return
    ans = backtest(rows)
    man = manifest()
    metrics = {
        "2018-25": summarize([r for r in ans if year(r) <= 2025]),
        "exploratory_2026": summarize([r for r in ans if year(r) == 2026]),
        "manifest": man,
    }
    os.makedirs(a.out, exist_ok=False)
    dump_json(os.path.join(a.out, "predictions.json"), ans)
    dump_json(os.path.join(a.out, "metrics.json"), metrics)
    dump_json(os.path.join(a.out, "manifest.json"), man)


if __name__ == "__main__":
    with threadpool_limits(limits=2):
        main()
