"""Does pre-debut external bowling style predict debut-year IPL outcome classes?"""

import argparse
import json
from collections import defaultdict
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import NamedTuple

import numpy as np
from threadpoolctl import threadpool_limits

from bowling_components import (
    CLASSES,
    PSEUDO,
    WICKET,
    NormClock,
    careers,
    classify,
    newton,
    probabilities,
    sha256,
)
from captain_context import bootstrap
from cricket import balls, load
from league_bridge import cohort as league_cohort
from league_prior import LEAGUES, external_stats
from over_data import charge, phase


YEARS = tuple(range(2018, 2027))
ARMS = ("A", "B", "C", "D", "E")
ARM_INDEX = {arm: i for i, arm in enumerate(ARMS)}
X_NAMES = (
    "bbl_log1p_attempts_div5",
    "cpl_log1p_attempts_div5",
    "psl_log1p_attempts_div5",
    "sma_log1p_attempts_div5",
    "first_six_phase_share_prior30",
    "middle_nine_phase_share_prior30",
    "last_five_phase_share_prior30",
)
PARAMETER_ORDER = (
    "intercept[class]; beta[class][x]; C adds b1,b2; "
    "D adds g; E adds g,d[class]"
)


@dataclass(frozen=True)
class Row:
    player: str
    day: date
    year: int
    source: np.ndarray
    x: np.ndarray | None
    z: np.ndarray | None
    r: float | None
    w: float | None
    norms: np.ndarray
    values: np.ndarray
    target_phase: np.ndarray
    target_class: np.ndarray
    target_runs: np.ndarray

    @property
    def covered(self):
        return self.x is not None

    @property
    def attempts(self):
        return len(self.target_class)

    @property
    def external_attempts(self):
        return int(self.source.sum())

    @property
    def external_phases(self):
        return self.source.sum(axis=0)


class RawAttempt(NamedTuple):
    start: date
    end: date
    mid: str
    phase: int
    cls: int
    runs: float


class InputAttempt(NamedTuple):
    end: date
    phase: int
    cls: int
    runs: float
    norm: np.ndarray
    values: np.ndarray


def canonical(matches):
    return sorted(
        matches,
        key=lambda item: (
            item[1]["info"]["dates"][0],
            item[1]["info"]["dates"][-1],
            str(item[0]),
        ),
    )


def ordered(rows):
    return sorted(rows, key=lambda row: row.player)


def guard_overlap(archives):
    seen = set()
    for league in ("ipl", *LEAGUES):
        ids = {mid for mid, _ in archives[league]}
        overlap = seen & ids
        if overlap:
            raise ValueError(f"Overlapping archive: {sorted(overlap)[0]}")
        seen |= ids


def external_mix(day, groups):
    """Pool strict pre-debut external attempts in fixed LEAGUES order."""
    source = np.zeros((len(LEAGUES), 3), dtype=np.int64)
    counts = np.zeros(7)
    norm_sum = np.zeros(7)
    run_residual = 0.0
    wicket_residual = 0.0
    for league, events in enumerate(groups):
        for a in events:
            if a.end >= day:
                continue
            source[league, a.phase] += 1
            counts[a.cls] += 1.0
            norm_sum += a.norm
            run_residual += a.runs - float(a.norm @ a.values)
            wicket_residual += float(a.cls == WICKET) - a.norm[WICKET]
    n = int(source.sum())
    if not n:
        return None, source
    e = norm_sum / n
    z = np.log((counts + PSEUDO * e) / ((n + PSEUDO) * e))
    r = run_residual / (n + PSEUDO)
    w = wicket_residual / (n + PSEUDO)
    x = np.r_[
        np.log1p(source.sum(axis=1)) / 5,
        source.sum(axis=0) / (30 + n),
    ]
    return (z, float(r), float(w), x), source


def build_rows(archives):
    guard_overlap(archives)
    ordered_archives = {k: canonical(archives[k]) for k in ("ipl", *LEAGUES)}
    records = {}
    archive_end = {}
    for league in ("ipl", *LEAGUES):
        record, _, end = careers(ordered_archives[league])
        records[league] = record
        archive_end[league] = end.isoformat()
    rows = []
    for player in sorted(records["ipl"]):
        events = records["ipl"][player]
        debut = events[0].start
        year = debut.year
        target = [a for a in events if a.end.year == year][:60]
        mix, source = external_mix(
            debut, [records[league].get(player, ()) for league in LEAGUES]
        )
        z = r = w = x = None
        if mix is not None:
            z, r, w, x = mix
        rows.append(
            Row(
                player,
                debut,
                year,
                source,
                x,
                z,
                r,
                w,
                events[0].norms.copy(),
                events[0].values.copy(),
                np.array([a.phase for a in target], dtype=int),
                np.array([a.cls for a in target], dtype=int),
                np.array([a.runs for a in target], dtype=float),
            )
        )
    meta = dict(
        archive_end=archive_end,
        archive_years={
            league: sorted(
                {
                    date.fromisoformat(m["info"]["dates"][-1]).year
                    for _, m in ordered_archives[league]
                }
            )
            for league in ("ipl", *LEAGUES)
        },
        records=records,
        matches=ordered_archives,
    )
    return ordered(rows), meta


def require_closed(meta):
    years = set(meta["archive_years"]["ipl"])
    missing = [year for year in YEARS if year not in years]
    if missing or max(years) < 2026:
        raise ValueError(f"IPL archive is not closed through 2026; missing {missing}")


def require_annual_support(rows):
    for year in YEARS:
        train = training_rows(rows, year)
        test = [r for r in rows if r.year == year and r.covered and r.attempts]
        if not train or not test:
            raise ValueError(f"Missing component-bridge evaluation support for {year}")


def target_counts(row):
    counts = np.zeros((3, 7))
    if row.attempts:
        np.add.at(counts, (row.target_phase, row.target_class), 1.0)
        counts /= row.attempts
    return counts


def spread(arm):
    if arm == "A":
        return np.zeros(0)
    base = np.full(56, 0.25)
    if arm == "B":
        return base
    if arm == "C":
        return np.r_[base, np.full(2, 100.0)]
    if arm == "D":
        return np.r_[base, 100.0]
    if arm == "E":
        return np.r_[base, 100.0, np.full(7, 0.25)]
    raise ValueError(f"Unknown arm {arm}")


def design(arm, row):
    if arm not in ARMS:
        raise ValueError(f"Unknown arm {arm}")
    if not row.covered:
        raise ValueError("Missing external evidence is not a zero feature row")
    matrix = np.zeros((7, len(spread(arm))))
    if arm == "A":
        return np.zeros(7), matrix
    matrix[:7, :7] = np.eye(7)
    for c in range(7):
        matrix[c, 7 + c * 7 : 7 + (c + 1) * 7] = row.x
    if arm == "B":
        return np.zeros(7), matrix
    if arm == "C":
        matrix[:, 56] = row.r * row.values
        matrix[WICKET, 57] = row.w
    elif arm == "D":
        matrix[:, 56] = row.z
    else:
        matrix[:, 56] = row.z
        for c in range(7):
            matrix[c, 57 + c] = row.z[c]
    return np.zeros(7), matrix


def training_rows(rows, year, *, covered_only=False):
    selected = [r for r in ordered(rows) if r.year < year and r.covered]
    if covered_only:
        return selected
    return [r for r in selected if r.attempts]


def fit_rows(rows, year, arm):
    theta = np.zeros(len(spread(arm)))
    train = training_rows(rows, year)
    if arm == "A" or not train:
        return theta
    counts = np.stack([target_counts(r) for r in train])
    base = np.stack([np.log(r.norms) for r in train])
    offsets = np.zeros((len(train), 7))
    matrices = np.stack([design(arm, r)[1] for r in train])
    return newton(counts, base, offsets, matrices, spread(arm), theta)


def fit_year(rows, year):
    return {arm: fit_rows(rows, year, arm) for arm in ARMS}


def fit_years(rows):
    return {year: fit_year(rows, year) for year in YEARS}


def predict(arm, row, theta):
    matrix = design(arm, row)[1]
    eta = np.log(row.norms) + (matrix @ theta)[None, :]
    return probabilities(eta)


def mixture(row):
    return (row.external_phases + 10.0) / (row.external_attempts + 30.0)


def distributions(q, row, unknown=False):
    if not unknown:
        return q[row.target_phase]
    mixed = mixture(row) @ q
    return np.repeat(mixed[None, :], row.attempts, axis=0)


def mean_log_loss(q, row, unknown=False):
    if not row.attempts:
        return None
    p = distributions(q, row, unknown)
    chosen = p[np.arange(row.attempts), row.target_class]
    return float(-np.log(chosen).mean())


def mean_run_mse(q, row, unknown=False):
    if not row.attempts:
        return None
    expected = (distributions(q, row, unknown) @ row.values).mean()
    return float((expected - row.target_runs.mean()) ** 2)


class Score(NamedTuple):
    row: Row
    loss: np.ndarray
    unknown_loss: np.ndarray
    mse: np.ndarray
    unknown_mse: np.ndarray


def evaluation_rows(rows):
    return sorted(
        (
            r
            for r in rows
            if r.year in YEARS and r.covered and r.attempts
        ),
        key=lambda r: (r.year, r.player),
    )


def score_rows(rows, fits):
    scored = []
    for row in evaluation_rows(rows):
        values = [np.zeros(len(ARMS)) for _ in range(4)]
        for j, arm in enumerate(ARMS):
            q = predict(arm, row, fits[row.year][arm])
            values[0][j] = mean_log_loss(q, row)
            values[1][j] = mean_log_loss(q, row, True)
            values[2][j] = mean_run_mse(q, row)
            values[3][j] = mean_run_mse(q, row, True)
        scored.append(Score(row, *values))
    return scored


def mean_columns(scored, column):
    if not scored:
        return None
    return {
        arm: float(np.mean([getattr(s, column)[j] for s in scored]))
        for j, arm in enumerate(ARMS)
    }


def player_loss(row, arm, theta, unknown=False):
    return mean_log_loss(predict(arm, row, theta), row, unknown)


def mean_row_loss(rows, arm, theta):
    values = [player_loss(r, arm, theta) for r in rows if r.attempts]
    return float(np.mean(values)) if values else None


def penalty(arm, theta):
    return float(0.5 * (theta * theta / spread(arm)).sum())


def contrast_report(scored, column="loss"):
    if not scored:
        raise ValueError("No covered scored players")
    values = np.stack([getattr(s, column) for s in scored])
    keys = [("ipl", s.row.year, s.row.player) for s in scored]
    delta = values[:, ARM_INDEX["D"], None] - values[:, [ARM_INDEX["B"], ARM_INDEX["C"]]]
    draws = bootstrap(keys).astype(float) @ delta / len(keys)
    low, high = np.quantile(draws, [0.025, 0.975], axis=0)
    years = np.array([s.row.year for s in scored])
    early = delta[years < 2026].mean(axis=0)
    return {
        name: dict(
            mean=float(delta[:, j].mean()),
            low=float(low[j]),
            high=float(high[j]),
            without2026=float(early[j]),
        )
        for j, name in enumerate(("D-B", "D-C"))
    }


def contrast_points(scored, column="loss"):
    if not scored:
        return None
    values = np.stack([getattr(s, column) for s in scored])
    delta = values[:, ARM_INDEX["D"], None] - values[:, [ARM_INDEX["B"], ARM_INDEX["C"]]]
    return {
        name: float(delta[:, j].mean())
        for j, name in enumerate(("D-B", "D-C"))
    }


def gate_passed(contrasts):
    return all(
        contrasts[key]["high"] < 0 and contrasts[key]["without2026"] < 0
        for key in ("D-B", "D-C")
    )


def donor_report(scored, fits, rows=None):
    groups = defaultdict(list)
    donor_pool = defaultdict(list)
    for s in scored:
        groups[s.row.year].append(s)
    for row in ordered(rows or [s.row for s in scored]):
        if row.year in YEARS and row.covered:
            donor_pool[row.year].append((row.player, row.z))
    rows_out = []
    annual = {}
    for year in sorted(groups):
        group = groups[year]
        values = []
        for s in group:
            donors = [z for player, z in donor_pool[year] if player != s.row.player] or [s.row.z]
            losses = []
            for z in donors:
                changed = replace(s.row, z=z)
                q = predict("D", changed, fits[year]["D"])
                p = distributions(q, changed)
                losses.append(-np.log(p[np.arange(s.row.attempts), s.row.target_class]))
            donor = float(np.mean(np.stack(losses)))
            values.append((s, donor, donor - s.loss[ARM_INDEX["B"]], donor - s.loss[ARM_INDEX["D"]]))
            rows_out.append((year, *values[-1][1:]))
        annual[year] = dict(
            players=len(values),
            donors=len(donor_pool[year]),
            donor_minus_B=float(np.mean([v[2] for v in values])),
            donor_minus_own_D=float(np.mean([v[3] for v in values])),
        )
    return dict(
        players=len(rows_out),
        donor_minus_B=float(np.mean([r[2] for r in rows_out])),
        donor_minus_own_D=float(np.mean([r[3] for r in rows_out])),
        annual=annual,
    )


def smat_report(scored):
    index = LEAGUES.index("sma")
    subset = [s for s in scored if s.row.source[index].sum() > 0]
    return dict(
        players=len(subset),
        attempts=sum(s.row.attempts for s in subset),
        losses=mean_columns(subset, "loss"),
        contrasts=contrast_points(subset),
    )


def coefficient_report(arm, theta):
    if arm == "A":
        return {}
    result = dict(
        intercept=theta[:7].tolist(),
        beta=theta[7:56].reshape(7, 7).tolist(),
    )
    if arm == "C":
        result.update(b1=float(theta[56]), b2=float(theta[57]))
    elif arm == "D":
        result.update(g=float(theta[56]))
    elif arm == "E":
        result.update(g=float(theta[56]), d=theta[57:64].tolist())
    return result


def support(rows):
    attempts = sum(r.attempts for r in rows)
    sources = (
        (np.stack([r.source for r in rows]).sum(axis=2) > 0).sum(axis=0).astype(int).tolist()
        if rows
        else [0] * len(LEAGUES)
    )
    return dict(
        players=len(rows),
        attempts=int(attempts),
        short_1_59=sum(0 < r.attempts < 60 for r in rows),
        complete_60=sum(r.attempts == 60 for r in rows),
        zero_target=sum(r.attempts == 0 for r in rows),
        source_players=sources,
    )


def annual_report(rows, fits, scored):
    by_year = defaultdict(list)
    for s in scored:
        by_year[s.row.year].append(s)
    result = {}
    for year in YEARS:
        train_covered = training_rows(rows, year, covered_only=True)
        train = [r for r in train_covered if r.attempts]
        test_all = [r for r in rows if r.year == year]
        test_covered = [r for r in test_all if r.covered]
        test = by_year[year]
        train_losses = {}
        objectives = {}
        for arm in ARMS:
            loss = mean_row_loss(train, arm, fits[year][arm])
            train_losses[arm] = loss
            objectives[arm] = (
                None
                if loss is None
                else loss * len(train) + penalty(arm, fits[year][arm])
            )
        result[year] = dict(
            support=dict(
                train=support(train),
                train_covered=len(train_covered),
                test=support(test_covered),
                test_debutants=len(test_all),
                test_uncovered=len(test_all) - len(test_covered),
                test_scored=len(test),
            ),
            losses=dict(
                train=train_losses,
                train_objective=objectives,
                test=mean_columns(test, "loss"),
                unknown_test=mean_columns(test, "unknown_loss"),
                mean_run_mse_test=mean_columns(test, "mse"),
                unknown_mean_run_mse_test=mean_columns(test, "unknown_mse"),
            ),
            coefficients={
                arm: coefficient_report(arm, fits[year][arm]) for arm in ARMS
            },
        )
    return result


def uncovered_report(rows, records):
    result = {}
    for year in YEARS:
        uncovered = sorted(
            (r for r in rows if r.year == year and not r.covered),
            key=lambda r: r.player,
        )
        leagues = {}
        for league in LEAGUES:
            counts = dict(never=0, only_on_or_after_debut=0, overlapping_incomplete=0)
            ids = dict(never=[], only_on_or_after_debut=[], overlapping_incomplete=[])
            for row in uncovered:
                events = records[league].get(row.player, ())
                if not events:
                    key = "never"
                elif all(a.start >= row.day for a in events):
                    key = "only_on_or_after_debut"
                else:
                    key = "overlapping_incomplete"
                counts[key] += 1
                ids[key].append(row.player)
            leagues[league] = dict(counts=counts, players=ids)
        result[year] = dict(
            uncovered=len(uncovered),
            players=[r.player for r in uncovered],
            diagnostic_only=True,
            leagues=leagues,
        )
    return result


def cohort_report(rows):
    evaluation = [r for r in rows if r.year in YEARS]
    covered = [r for r in evaluation if r.covered]
    return dict(
        players=len(rows),
        pre2018=sum(r.year < 2018 for r in rows),
        evaluation_debutants=len(evaluation),
        evaluation_covered=len(covered),
        evaluation_scored=sum(bool(r.covered and r.attempts) for r in evaluation),
        evaluation_attempts=sum(r.attempts for r in covered),
        source_players=(
            (np.stack([r.source for r in covered]).sum(axis=2) > 0).sum(axis=0).astype(int).tolist()
            if covered
            else [0] * len(LEAGUES)
        ),
    )


def make_report(rows, meta, fits, scored, hashes):
    contrasts = contrast_report(scored)
    passed = gate_passed(contrasts)
    primary = dict(
        players=len(scored),
        attempts=sum(s.row.attempts for s in scored),
        losses=mean_columns(scored, "loss"),
        contrasts=contrasts,
        passed=passed,
    )
    secondary = dict(
        unknown_phase=dict(
            losses=mean_columns(scored, "unknown_loss"),
            contrasts=contrast_points(scored, "unknown_loss"),
        ),
        mean_run_mse=mean_columns(scored, "mse"),
        unknown_mean_run_mse=mean_columns(scored, "unknown_mse"),
    )
    gate = dict(
        passed=passed,
        resamples=10000,
        seed=42,
        contrasts=contrasts,
        rule="both D-B and D-C upper endpoints below zero and both points negative without 2026",
    )
    return dict(
        protocol="component-bridge",
        classes=list(CLASSES),
        arms=list(ARMS),
        leagues=list(LEAGUES),
        years=list(YEARS),
        x_columns=list(X_NAMES),
        parameter_order=PARAMETER_ORDER,
        archive_end=meta["archive_end"],
        archive_years=meta["archive_years"],
        sha256=hashes,
        cohort=cohort_report(rows),
        uncovered=uncovered_report(rows, meta["records"]),
        annual=annual_report(rows, fits, scored),
        primary=primary,
        secondary=secondary,
        controls=dict(donor=donor_report(scored, fits, rows), smat=smat_report(scored)),
        gate=gate,
        passed=passed,
    )


def load_archives():
    archives = {"ipl": load("ipl_json.zip")}
    for league in LEAGUES:
        archives[league] = load(f"{league}_json.zip")
    return archives


def archive_hashes():
    paths = ["ipl_json.zip", *(f"{league}_json.zip" for league in LEAGUES)]
    return {path: sha256(path) for path in sorted(paths)}


def run(archives):
    rows, meta = build_rows(archives)
    require_closed(meta)
    require_annual_support(rows)
    fits = fit_years(rows)
    scored = score_rows(rows, fits)
    return make_report(rows, meta, fits, scored, archive_hashes())


def exact_array(a, b, label):
    if not np.array_equal(a, b):
        raise AssertionError(f"Truncation changed {label}")


def exact_scalar(a, b, label):
    if type(a) is not type(b) or a != b:
        raise AssertionError(f"Truncation changed {label}")


def compare_row(original, rebuilt, label, *, labels=True):
    for name in ("player", "day", "year", "r", "w"):
        exact_scalar(getattr(original, name), getattr(rebuilt, name), f"{label} {name}")
    names = ["source", "x", "z", "norms", "values"]
    if labels:
        names += ["target_phase", "target_class", "target_runs"]
    for name in names:
        a = getattr(original, name)
        b = getattr(rebuilt, name)
        if (a is None) != (b is None):
            raise AssertionError(f"Truncation changed {label} {name} presence")
        if a is not None:
            exact_array(a, b, f"{label} {name}")


def end_ordered(matches):
    return sorted(
        matches,
        key=lambda item: (item[1]["info"]["dates"][-1], str(item[0])),
    )


def prefix_states(matches, days):
    """Independent strict end-date replay, once for many cutoff days."""
    ordered_matches = end_ordered(matches)
    clock = NormClock()
    states = {}
    pos = 0
    for day in sorted(set(days)):
        while pos < len(ordered_matches):
            mid, match = ordered_matches[pos]
            if date.fromisoformat(match["info"]["dates"][-1]) >= day:
                break
            clock.update(match, mid)
            pos += 1
        states[day] = clock.freeze(day)
    return states


def raw_league(matches):
    events = defaultdict(list)
    starts = set()
    for mid, match in canonical(matches):
        info = match["info"]
        start, end = map(date.fromisoformat, (info["dates"][0], info["dates"][-1]))
        starts.add(start)
        ids = info["registry"]["people"]
        for _, over, ball in balls(match):
            player = ids.get(ball["bowler"])
            if not player:
                raise ValueError("Missing registry ID")
            events[player].append(
                RawAttempt(
                    start,
                    end,
                    str(mid),
                    phase(over),
                    classify(ball),
                    float(charge(ball)[0]),
                )
            )
    return dict(events=events, states=prefix_states(matches, starts))


def input_events(events, states, cutoff):
    result = []
    for a in events:
        if a.end < cutoff:
            norms, values = states[a.start]
            result.append(
                InputAttempt(a.end, a.phase, a.cls, a.runs, norms[a.phase], values)
            )
    return result


def check_player_order(events):
    last_mid = None
    last_end = None
    for a in events:
        if a.mid != last_mid and last_end is not None and last_end >= a.start:
            raise ValueError("Ambiguous player match order")
        last_mid = a.mid
        last_end = a.end


def independent_row(player, raw_ipl, raw_external):
    events = raw_ipl["events"].get(player, ())
    if not events:
        return None
    check_player_order(events)
    debut = events[0].start
    year = debut.year
    target = [a for a in events if a.end.year == year][:60]
    groups = [
        input_events(
            raw_external[league]["events"].get(player, ()),
            raw_external[league]["states"],
            debut,
        )
        for league in LEAGUES
    ]
    mix, source = external_mix(debut, groups)
    z = r = w = x = None
    if mix is not None:
        z, r, w, x = mix
    norms, values = raw_ipl["states"][debut]
    return Row(
        player,
        debut,
        year,
        source,
        x,
        z,
        r,
        w,
        norms.copy(),
        values.copy(),
        np.array([a.phase for a in target], dtype=int),
        np.array([a.cls for a in target], dtype=int),
        np.array([a.runs for a in target], dtype=float),
    )


def independent_cohort(events_by_player, cutoff):
    result = {}
    for player in sorted(events_by_player):
        events = [a for a in events_by_player[player] if a.end < cutoff]
        if not events:
            continue
        check_player_order(events)
        debut = events[0].start
        target = [a for a in events if a.end.year == debut.year][:60]
        result[player] = (debut, len(target))
    return result


def compare_with_league_bridge(ipl_matches, rows):
    old = league_cohort(ipl_matches)
    if set(old) != {r.player for r in rows}:
        raise AssertionError("Cohort IDs differ from league_bridge.cohort")
    by_player = {r.player: r for r in rows}
    checks = 0
    for player in sorted(old):
        row = by_player[player]
        if row.day.isoformat() != old[player].day or row.attempts != old[player].attempts:
            raise AssertionError(f"Cohort date/attempts differ for {player}")
        checks += 1
    requests = defaultdict(set)
    keys = [(r.day.isoformat(), r.player) for r in ordered(rows)]
    for day, player in keys:
        requests[day].add(player)
    stats = external_stats(dict(ipl_matches), requests, keys)
    coverage = 0
    for row, stat in zip(ordered(rows), stats, strict=True):
        exact_array(row.source, stat[:, :, 0], f"old bridge coverage {row.player}")
        coverage += 1
    return checks, coverage


def mutate_later_archives(archives, cutoff):
    changed = deepcopy(archives)
    for league in ("ipl", *LEAGUES):
        for _, match in changed[league]:
            end = date.fromisoformat(match["info"]["dates"][-1])
            if end < cutoff:
                continue
            for innings in match.get("innings", []):
                for over in innings.get("overs", []):
                    for ball in over.get("deliveries", []):
                        runs = ball.get("runs")
                        if runs is None or "batter" not in runs:
                            continue
                        batter = runs["batter"]
                        total = runs.get("total", batter)
                        runs["batter"] = (batter + 1) % 7
                        runs["total"] = (total + 1) % 7
    return changed


def audit(archives):
    rows, meta = build_rows(archives)
    require_closed(meta)
    require_annual_support(rows)
    by_player = {r.player: r for r in rows}
    fits = fit_years(rows)
    cohort_checks, coverage_checks = compare_with_league_bridge(
        meta["matches"]["ipl"], rows
    )
    raw = {"ipl": raw_league(meta["matches"]["ipl"])}
    raw.update({league: raw_league(meta["matches"][league]) for league in LEAGUES})
    rebuilt = {}
    input_checks = 0
    for row in rows:
        rebuilt[row.player] = independent_row(row.player, raw["ipl"], raw)
        if rebuilt[row.player] is None:
            raise AssertionError(f"Independent replay lost {row.player}")
        compare_row(row, rebuilt[row.player], f"debut {row.player}", labels=False)
        input_checks += 1
    debut_prediction_checks = 0
    for row in rows:
        if row.year not in fits or not row.covered:
            continue
        for arm in ARMS:
            exact_array(
                predict(arm, row, fits[row.year][arm]),
                predict(arm, rebuilt[row.player], fits[row.year][arm]),
                f"debut prediction {row.player} {arm}",
            )
            debut_prediction_checks += 1

    cohort_prefix_checks = row_checks = theta_checks = prediction_checks = 0
    mutation_row_checks = mutation_theta_checks = mutation_prediction_checks = 0
    for year in YEARS:
        cutoff = date(year, 1, 1)
        prefix = independent_cohort(raw["ipl"]["events"], cutoff)
        expected = {
            r.player: (r.day, r.attempts) for r in rows if r.year < year
        }
        got = {p: v for p, v in prefix.items() if v[0].year < year}
        if got != expected:
            raise AssertionError(f"Annual truncation changed training cohort {year}")
        cohort_prefix_checks += len(expected)
        train_keys = sorted(expected)
        train_rows = [rebuilt[p] for p in train_keys]
        for p in train_keys:
            compare_row(
                by_player[p],
                rebuilt[p],
                f"{year} training {p}",
            )
            row_checks += 1
        truncated_theta = fit_year(train_rows, year)
        for arm in ARMS:
            exact_array(
                fits[year][arm],
                truncated_theta[arm],
                f"annual theta {year} {arm}",
            )
            theta_checks += 1
        for row in train_rows:
            if not row.covered:
                continue
            original = by_player[row.player]
            for arm in ARMS:
                exact_array(
                    predict(arm, original, fits[year][arm]),
                    predict(arm, row, truncated_theta[arm]),
                    f"annual prediction {year} {row.player} {arm}",
                )
                prediction_checks += 1
        mutated_archives = mutate_later_archives(archives, cutoff)
        mutated_rows, _ = build_rows(mutated_archives)
        mutated_theta = fit_year(mutated_rows, year)
        mutated_by_player = {r.player: r for r in mutated_rows}
        for arm in ARMS:
            exact_array(
                fits[year][arm],
                mutated_theta[arm],
                f"mutation theta {year} {arm}",
            )
            mutation_theta_checks += 1
        for row in train_rows:
            original = by_player[row.player]
            mutated_row = mutated_by_player[row.player]
            compare_row(original, mutated_row, f"mutation row {year} {row.player}")
            mutation_row_checks += 1
            if not row.covered:
                continue
            for arm in ARMS:
                exact_array(
                    predict(arm, original, fits[year][arm]),
                    predict(arm, mutated_row, mutated_theta[arm]),
                    f"mutation prediction {year} {row.player} {arm}",
                )
                mutation_prediction_checks += 1
    for name, count in (
        ("cohort", cohort_checks),
        ("old-bridge coverage", coverage_checks),
        ("debut input", input_checks),
        ("debut prediction", debut_prediction_checks),
        ("annual cohort", cohort_prefix_checks),
        ("annual training row", row_checks),
        ("annual theta", theta_checks),
        ("annual prediction", prediction_checks),
        ("mutation row", mutation_row_checks),
        ("mutation theta", mutation_theta_checks),
        ("mutation prediction", mutation_prediction_checks),
    ):
        print(f"{name} checks: {count}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", action="store_true")
    args = parser.parse_args()
    with threadpool_limits(1):
        archives = load_archives()
        if args.audit:
            audit(archives)
            return
        report = run(archives)
    Path("component-bridge.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(report["passed"])


if __name__ == "__main__":
    main()
