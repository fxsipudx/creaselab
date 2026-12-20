import json, warnings
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from cricket import load
from shot_labels import load_labels
from sequence_data import events
from sequence_features import features
from sequence_fit import score
from sequence_report import summarize


def masked_rows(rows, year):
    def bad(r):
        return len(r["history"]) != 3 or any(t[4] != r["bowler"] for t in r["history"])

    return [
        {**r, "targets": {}} if r["year"] == year and bad(r) else dict(r) for r in rows
    ]


def main():
    matches = load("ipl_json.zip")
    rows = list(events(matches, load_labels(matches)))
    x = [features(r) for r in rows]
    results = []
    for year in range(2021, 2025):
        results.extend(score(masked_rows(rows, year), x, year))
    print(json.dumps(summarize(results)))


if __name__ == "__main__":
    warnings.simplefilter("error", ConvergenceWarning)
    with threadpool_limits(1):
        main()
