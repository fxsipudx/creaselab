"""Historical direct contribution test. No fitted bridge or winner labels."""

import argparse
import json
from collections import defaultdict
from datetime import date
from itertools import groupby
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import component_ability
import cricket
import opportunity
from contribution import State, contribution
from delivery_data import RECODE
from delivery_study import fitted
from eras import FILES, outcome
from opportunity_study import replay
from over_data import phase
from resource_level import resources
from resource_value import Resource, transitions
from study_io import sha256


def conversion_data(matches):
    totals = defaultdict(lambda: np.zeros((3, 6, 6)))
    for _, m in matches:
        year = int(m["info"]["dates"][0][:4])
        for inn, over, ball in cricket.balls(m):
            if inn:
                break
            legal = not {"wides", "noballs"}.intersection(ball.get("extras", {}))
            dismissals = sum(
                w["kind"] not in ("retired hurt", "retired not out")
                for w in ball.get("wickets", [])
            )
            runs = ball["runs"]["total"]
            totals[year][phase(over), RECODE[outcome(ball)]] += (
                runs,
                dismissals,
                legal,
                1,
                runs**2,
                runs * legal,
            )
    return totals


def models(matches, keys, data, reference, *, moments=None):
    years = np.repeat([r["year"] for r in keys], [r["n"] for r in keys])
    x = np.column_stack(
        (
            np.eye(6)[data[:, 0].astype(int)],
            np.eye(4)[data[:, 1].astype(int)],
            data[:, 2:6],
            data[:, 8:26],
        )
    )
    y = data[:, -1].astype(int)
    totals = conversion_data(matches)
    result = {}
    for year in range(2018, 2027):
        train = np.flatnonzero((years >= year - 6) & (years < year))
        test = np.flatnonzero(years == year)
        scaler, clf = fitted(x, train, y)
        p = clf.predict_proba(scaler.transform(x[test]))
        loss = -np.log(p[np.arange(len(test)), y[test]])
        batch = [r for r in keys if r["year"] == year]
        sizes = np.array([r["n"] for r in batch])
        means = np.add.reduceat(loss, sizes.cumsum() - sizes) / sizes
        if not np.array_equal(means, [reference[r["id"]] for r in batch]):
            raise ValueError(f"B2 replay changed in {year}")
        events = sum(totals[t] for t in range(year - 6, year))
        if (events[:, :, 3] == 0).any():
            raise ValueError("Empty phase/class conversion")
        conversion = events[:, :, :3] / events[:, :, 3:4]
        if moments is not None:
            moments[year] = events[:, :, [0, 2, 4, 5]] / events[:, :, 3:4]
        hazard = events[:, :, 1].sum(axis=1) / events[:, :, 2].sum(axis=1)
        result[year] = (
            scaler,
            clf,
            np.median(x[train, 11:13], axis=0),
            conversion,
            hazard,
        )
    return result


def snapshot(day, scalar, components):
    # Released histories replace their arrays on the first later-day update.
    # Copy the mappings so future entrants are not visible at this cutoff.
    original = scalar.players.copy()
    history = components.players.copy()
    stamp = date.fromisoformat(day).toordinal()

    def profile(role, pid, stage):
        if pid not in original or (role, pid) not in history:
            return 0.0, np.zeros(8 + 2 * role)
        last, values = original[pid]
        exposure = values[role, stage, 0] * 2 ** ((last - stamp) / 365)
        last, values = history[role, pid]
        stats = values * 2 ** ((last - stamp) / 365)
        n, s = np.stack((stats[stage], stats.sum(axis=0)), axis=1)
        return exposure, (s / (100 + n))[:, : 4 + role].ravel()

    return profile


def plans(eligible, saved):
    rows = opportunity.panel(include_unreached=True, forecast_only=eligible)
    result = {}
    checked = 0
    for mid, group in groupby(replay(rows), lambda r: r["id"]):
        records = list(group)
        for r in records:
            if r["n"]:
                if r != saved[checked]:
                    raise ValueError(f"Opportunity replay changed: {mid}")
                checked += 1
        if mid not in eligible:
            continue
        first = sorted(
            (r for r in records if r["inn"] == 0), key=lambda r: (r["role"], r["stage"])
        )
        result[mid] = (
            np.array([r["competitive"] for r in first]).reshape(2, 3, 11),
            np.array([r["budget"] for r in first]).reshape(2, 3),
        )
    if checked != len(saved) or result.keys() != eligible:
        raise ValueError("Opportunity panel incomplete")
    return result


def forecast(
    match,
    f,
    plan,
    profile,
    model,
    par,
    table,
    wicket_table,
    *,
    moments=None,
    by_phase=False,
):
    first = opportunity.batting_first(f)
    other = next(t for t in f["teams"] if t != first)
    state = State(first, [list(f["xi"][t]) for t in (first, other)])
    state.score = match["innings"][0].get("penalty_runs", {}).get("pre", 0)
    ids = match["info"]["registry"]["people"]

    def predict():
        left = 120 - state.legal
        base = np.array([table[left, state.wickets], wicket_table[left, state.wickets]])
        extra = {}
        options = {}
        if by_phase:
            options["phase_effects"] = np.zeros((3, 2))
        effects = contribution(
            state, plan, profile, model, par, moments=moments, **options
        )
        if by_phase:
            extra["phase_effects"] = options["phase_effects"].tolist()
        if moments is not None:
            extra["variance_excess"] = effects[:, 2].tolist()
            effects = effects[:, :2]
        estimate = np.maximum(0, base + effects.sum(axis=0))
        estimate[1] = min(estimate[1], 10 - state.wickets)
        return dict(
            at=state.legal,
            score=state.score,
            lost=state.wickets,
            base=base.tolist(),
            effects=effects.tolist(),
            bridge=estimate.tolist(),
            **extra,
        )

    yield predict()
    for inn, over, ball in cricket.balls(match):
        if inn:
            break
        if state.observe(over, ball, ids):
            yield predict()
        if state.legal >= 90:
            break


def run(matches, *, dispersion=False, by_phase=False):
    tables, totals = resources(matches)
    eligible = {
        mid
        for mid, m in matches
        if mid in totals and "2018" <= m["info"]["dates"][0][:4] <= "2026"
    }
    saved = json.loads(Path("opportunity-results/predictions.json").read_text())
    schedules = plans(eligible, saved)
    profiles = {}

    def capture(mid, day, scalar, components):
        if mid in eligible:
            profiles[mid] = snapshot(day, scalar, components)

    keys, data, _ = component_ability.panel(matches, snapshot=capture)
    reference = {
        r["id"]: r["B2"]
        for r in json.loads(Path("ablation-results/matches.json").read_text())
    }
    moments = {} if dispersion else None
    fitted_models = models(matches, keys, data, reference, moments=moments)
    metadata = {r["id"]: r for r in keys}
    original = {
        (r["id"], int(r["point"][5:]) * 6): (r["scaled"], r["actual"])
        for r in json.loads(Path("resource-level-results/remaining.json").read_text())
    }
    wickets = Resource()
    records = []
    for year, group in groupby(
        matches, lambda item: int(item[1]["info"]["dates"][0][:4])
    ):
        wicket_table = wickets.table()
        for mid, m in group:
            events = transitions(m)
            wickets.update([(b, w, legal, out, out) for b, w, legal, out, _ in events])
            if mid not in eligible:
                continue
            par = metadata[mid]["par"]
            table = tables[year] * (par / tables[year][120, 0])
            predictions = forecast(
                m,
                cricket.fixture(m),
                schedules[mid],
                profiles[mid],
                fitted_models[year],
                par,
                table,
                wicket_table,
                moments=moments[year] if dispersion else None,
                by_phase=by_phase,
            )
            for r in predictions:
                actual = [
                    totals[mid] - r["score"],
                    sum(e[3] for e in events) - r["lost"],
                ]
                if r["at"] and original.pop((mid, r["at"])) != (
                    r["base"][0],
                    actual[0],
                ):
                    raise ValueError("Scaled resource mismatch")
                records.append(dict(metadata[mid], **r, actual=actual))
    if original:
        raise ValueError("Missing resource checkpoints")
    return records


def metrics(rows):
    by_match = defaultdict(list)
    for r in rows:
        error = np.array([r["base"], r["bridge"]]) - r["actual"]
        by_match[r["year"], r["id"]].append(error**2)
    years = np.array([k[0] for k in sorted(by_match)])
    mse = np.stack([np.mean(by_match[k], axis=0) for k in sorted(by_match)])
    delta = mse[:, 1] - mse[:, 0]
    rng = np.random.default_rng(42)
    draws = np.zeros((10000, 2))
    for year in np.unique(years):
        group = delta[years == year]
        draws += group[rng.integers(len(group), size=(len(draws), len(group)))].sum(
            axis=1
        )
    ci = np.quantile(draws / len(delta), [0.025, 0.975], axis=0).T
    omitted = delta[years < 2026].mean(axis=0)
    avg = delta.mean(axis=0)
    return dict(
        matches=len(delta),
        states=len(rows),
        rmse=np.sqrt(mse.mean(axis=0)).tolist(),
        delta_mse=avg.tolist(),
        ci95=ci.tolist(),
        without_2026=omitted.tolist(),
        passed=bool(avg[0] < 0 and ci[0, 1] < 0 and omitted[0] < 0 and avg[1] <= 0),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("contribution-results"))
    out = parser.parse_args().out
    if out.exists():
        raise FileExistsError(out)
    with threadpool_limits(1):
        rows = run(cricket.load("ipl_json.zip"))
    report = {"all": metrics(rows), "live": metrics([r for r in rows if r["at"]])}
    for at in (0, 36, 60, 90):
        report[str(at)] = metrics([r for r in rows if r["at"] == at])
    files = [
        *FILES.values(),
        "opportunity-results/predictions.json",
        "ablation-results/matches.json",
        "resource-level-results/remaining.json",
        "contribution.py",
        "contribution_study.py",
        "component_ability.py",
        "delivery_study.py",
        "delivery_data.py",
        "cricket.py",
        "opportunity.py",
        "opportunity_study.py",
        "bowling_projection.py",
        "eras.py",
        "over_data.py",
        "venue.py",
        "resource_level.py",
        "resource_value.py",
        "era_ratings.py",
        "score_curve.py",
        "study_io.py",
    ]
    out.mkdir(parents=True, exist_ok=False)
    for name, obj in (
        ("predictions", rows),
        ("metrics", report),
        ("manifest", {str(p): sha256(p) for p in files}),
    ):
        (out / (name + ".json")).write_text(json.dumps(obj, allow_nan=False) + "\n")
    print(json.dumps(report["all"], indent=2))


if __name__ == "__main__":
    main()
