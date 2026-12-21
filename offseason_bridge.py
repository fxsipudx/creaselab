"""Does latest-offseason external bowling style add to established IPL history?"""

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple

import numpy as np
from threadpoolctl import threadpool_limits

from bowling_components import (
    CLASSES,
    PSEUDO,
    WICKET,
    NormClock,
    careers,
    newton,
    probabilities,
    sha256,
)
from component_bridge import (
    X_NAMES,
    canonical,
    external_mix,
    guard_overlap,
    mixture,
    target_counts,
)
from cricket import load
from league_prior import LEAGUES


SEASONS = tuple(range(2009, 2027))
TEST_YEARS = tuple(range(2018, 2027))
ARMS = ("A", "B", "C", "D", "E")
ARM_INDEX = {arm: i for i, arm in enumerate(ARMS)}
IPL_X_NAMES = (
    "ipl_log1p_attempts_div5",
    "ipl_first_six_count_div_nplus30",
    "ipl_middle_nine_count_div_nplus30",
    "ipl_last_five_count_div_nplus30",
)
PARAMETER_ORDER = (
    "intercept[class]; beta_ipl[class][4]; g; beta_external[class][7]; "
    "D adds b1,b2; E instead adds h"
)


class Season(NamedTuple):
    opener: date
    last_end: date
    norms: np.ndarray
    values: np.ndarray


@dataclass(frozen=True)
class Row:
    player: str
    year: int
    opener: date
    previous_end: date
    source: np.ndarray
    x: np.ndarray | None
    z: np.ndarray | None
    r: float | None
    w: float | None
    stale_z: np.ndarray | None
    ipl_x: np.ndarray
    z_ipl: np.ndarray
    previous_phase_counts: np.ndarray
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


def ordered(rows):
    return sorted(rows, key=lambda row: (row.year, row.player))


def day(match, position):
    return date.fromisoformat(match["info"]["dates"][position])


def frozen_norms(matches, cutoff):
    clock = NormClock()
    for mid, match in sorted(matches, key=lambda item: (day(item[1], -1), str(item[0]))):
        if day(match, -1) < cutoff:
            clock.update(match, mid)
    return clock.freeze(cutoff)


def make_calendar(matches):
    groups = defaultdict(list)
    for mid, match in canonical(matches):
        start, end = day(match, 0), day(match, -1)
        if start.year != end.year:
            raise ValueError("Cross-year IPL match")
        groups[start.year].append((start, end))
    return {
        year: Season(
            min(start for start, _ in items),
            max(end for _, end in items),
            *frozen_norms(matches, min(start for start, _ in items)),
        )
        for year, items in groups.items()
    }


def ipl_style(events):
    if not events:
        raise ValueError("Eligible returner has no pre-opener IPL history")
    n = len(events)
    counts = np.bincount([a.cls for a in events], minlength=7).astype(float)
    expected = np.mean([a.norm for a in events], axis=0)
    z = np.log((counts + PSEUDO * expected) / ((n + PSEUDO) * expected))
    phases = np.bincount([a.phase for a in events], minlength=3).astype(float)
    return np.r_[np.log1p(n) / 5, phases / (n + 30.0)], z


def window_groups(records, player, lower, upper):
    return [
        tuple(
            a
            for a in records[league].get(player, ())
            if a.start > lower and a.end < upper
        )
        for league in LEAGUES
    ]


def unpack_mix(mix):
    z = r = w = x = None
    if mix is not None:
        z, r, w, x = mix
    return z, r, w, x


def build_rows(archives, calendar=None):
    guard_overlap(archives)
    matches = {k: canonical(archives[k]) for k in ("ipl", *LEAGUES)}
    for _, match in matches["ipl"]:
        if day(match, 0).year != day(match, -1).year:
            raise ValueError("Cross-year IPL match")
    records = {}
    archive_end = {}
    for league in ("ipl", *LEAGUES):
        record, _, end = careers(matches[league])
        records[league] = record
        archive_end[league] = end.isoformat()
    if calendar is None:
        calendar = make_calendar(matches["ipl"])
    years = sorted(y for y in calendar if y in SEASONS and y - 1 in calendar)
    rows = []
    for player in sorted(records["ipl"]):
        events = records["ipl"][player]
        by_year = defaultdict(list)
        for a in events:
            by_year[a.end.year].append(a)
        for year in years:
            previous = by_year.get(year - 1)
            if not previous:
                continue
            season = calendar[year]
            opener = season.opener
            history = [a for a in events if a.end < opener]
            x_ipl, z_ipl = ipl_style(history)
            prior = calendar[year - 1]
            mix, source = external_mix(
                opener,
                window_groups(records, player, prior.last_end, opener),
            )
            z, r, w, x = unpack_mix(mix)
            stale_z = None
            if year - 2 in calendar:
                older = calendar[year - 1]
                stale_mix, _ = external_mix(
                    older.opener,
                    window_groups(
                        records, player, calendar[year - 2].last_end, older.opener
                    ),
                )
                if stale_mix is not None:
                    stale_z = stale_mix[0]
            target = by_year.get(year, [])[:60]
            rows.append(
                Row(
                    player,
                    year,
                    opener,
                    prior.last_end,
                    source,
                    x,
                    z,
                    r,
                    w,
                    stale_z,
                    x_ipl,
                    z_ipl,
                    np.bincount([a.phase for a in previous], minlength=3).astype(float),
                    season.norms.copy(),
                    season.values.copy(),
                    np.array([a.phase for a in target], dtype=int),
                    np.array([a.cls for a in target], dtype=int),
                    np.array([a.runs for a in target], dtype=float),
                )
            )
    meta = dict(
        archive_end=archive_end,
        archive_years={
            league: sorted({day(m, -1).year for _, m in matches[league]})
            for league in ("ipl", *LEAGUES)
        },
        calendar=calendar,
        matches=matches,
        records=records,
    )
    return ordered(rows), meta


def require_closed(meta):
    years = set(meta["calendar"])
    missing = [year for year in range(2008, 2027) if year not in years]
    if missing:
        raise ValueError(f"IPL archive is not closed through 2026; missing {missing}")


def training_rows(rows, year):
    return ordered(
        r for r in rows if r.year < year and r.covered and r.attempts
    )


def require_annual_support(rows):
    for year in TEST_YEARS:
        test = [r for r in rows if r.year == year and r.covered and r.attempts]
        if not training_rows(rows, year) or not test:
            raise ValueError(f"Missing offseason-bridge evaluation support for {year}")


def spread(arm):
    if arm not in ARMS:
        raise ValueError(f"Unknown arm {arm}")
    parts = [np.full(35, 0.25)]
    if arm != "A":
        parts.append(np.full(1, 100.0))
    if arm in ("C", "D", "E"):
        parts.append(np.full(49, 0.25))
    if arm == "D":
        parts.append(np.full(2, 100.0))
    if arm == "E":
        parts.append(np.full(1, 100.0))
    return np.concatenate(parts)


def design(arm, row):
    if arm not in ARMS:
        raise ValueError(f"Unknown arm {arm}")
    matrix = np.zeros((7, len(spread(arm))))
    matrix[:7, :7] = np.eye(7)
    for c in range(7):
        matrix[c, 7 + c * 4 : 7 + (c + 1) * 4] = row.ipl_x
    pos = 35
    if arm != "A":
        matrix[:, pos] = row.z_ipl
        pos += 1
    if arm in ("C", "D", "E"):
        if not row.covered:
            raise ValueError("Missing external evidence is not a zero feature row")
        for c in range(7):
            matrix[c, pos + c * 7 : pos + (c + 1) * 7] = row.x
        pos += 49
    if arm == "D":
        matrix[:, pos] = row.r * row.values
        matrix[WICKET, pos + 1] = row.w
    elif arm == "E":
        matrix[:, pos] = row.z
    return matrix


def fit_rows(rows, year, arm):
    theta = np.zeros(len(spread(arm)))
    train = training_rows(rows, year)
    if not train:
        return theta
    counts = np.stack([target_counts(r) for r in train])
    base = np.stack([np.log(r.norms) for r in train])
    offsets = np.zeros((len(train), 7))
    matrices = np.stack([design(arm, r) for r in train])
    return newton(counts, base, offsets, matrices, spread(arm), theta)


def fit_year(rows, year):
    return {arm: fit_rows(rows, year, arm) for arm in ARMS}


def fit_years(rows):
    return {year: fit_year(rows, year) for year in TEST_YEARS}


def predict(arm, row, theta):
    eta = np.log(row.norms) + (design(arm, row) @ theta)[None, :]
    return probabilities(eta)


def previous_mixture(row):
    proxy = SimpleNamespace(
        external_phases=row.previous_phase_counts,
        external_attempts=int(row.previous_phase_counts.sum()),
    )
    return mixture(proxy)


def distributions(q, row, unknown=False):
    if not unknown:
        return q[row.target_phase]
    mixed = previous_mixture(row) @ q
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
        (r for r in rows if r.year in TEST_YEARS and r.covered and r.attempts),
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


def contrast_values(scored, column="loss"):
    values = np.stack([getattr(s, column) for s in scored])
    comparisons = (("E", "B"), ("E", "C"), ("E", "D"))
    index = [ARM_INDEX[b] for _, b in comparisons]
    return comparisons, values[:, ARM_INDEX["E"], None] - values[:, index]


def contrast_report(scored, column="loss", draws=10000, seed=42):
    if not scored:
        raise ValueError("No covered scored player-seasons")
    comparisons, delta = contrast_values(scored, column)
    players = sorted({s.row.player for s in scored})
    player_index = {p: i for i, p in enumerate(players)}
    sums = np.zeros((len(players), len(comparisons)))
    counts = np.zeros(len(players), dtype=int)
    for s, row_delta in zip(scored, delta, strict=True):
        j = player_index[s.row.player]
        sums[j] += row_delta
        counts[j] += 1
    rng = np.random.default_rng(seed)
    samples = []
    for start in range(0, draws, 500):
        size = min(500, draws - start)
        draw = rng.multinomial(
            len(players), np.full(len(players), 1 / len(players)), size=size
        )
        samples.append((draw @ sums) / (draw @ counts)[:, None])
    low, high = np.quantile(np.vstack(samples), [0.025, 0.975], axis=0)
    years = np.array([s.row.year for s in scored])
    early = delta[years < 2026].mean(axis=0)
    return {
        f"{a}-{b}": dict(
            mean=float(delta[:, j].mean()),
            low=float(low[j]),
            high=float(high[j]),
            without2026=float(early[j]),
        )
        for j, (a, b) in enumerate(comparisons)
    }


def contrast_points(scored, column="loss"):
    if not scored:
        return None
    comparisons, delta = contrast_values(scored, column)
    return {
        f"{a}-{b}": float(delta[:, j].mean())
        for j, (a, b) in enumerate(comparisons)
    }


def gate_passed(contrasts):
    return all(
        contrasts[key]["high"] < 0 and contrasts[key]["without2026"] < 0
        for key in ("E-B", "E-C")
    )


def support(rows):
    sources = (
        (np.stack([r.source for r in rows]).sum(axis=2) > 0).sum(axis=0).astype(int).tolist()
        if rows
        else [0] * len(LEAGUES)
    )
    return dict(
        player_seasons=len(rows),
        players=len({r.player for r in rows}),
        attempts=sum(r.attempts for r in rows),
        zero_target=sum(r.attempts == 0 for r in rows),
        short_1_59=sum(0 < r.attempts < 60 for r in rows),
        complete_60=sum(r.attempts == 60 for r in rows),
        source_players=sources,
    )


def opportunity_report(rows):
    result = {}
    for year in sorted({r.year for r in rows}):
        annual = {}
        for covered in (False, True):
            group = sorted(
                (r for r in rows if r.year == year and r.covered == covered),
                key=lambda r: r.player,
            )
            buckets = {}
            for label, pred in (
                ("0", lambda r: r.attempts == 0),
                ("1-59", lambda r: 0 < r.attempts < 60),
                ("60", lambda r: r.attempts == 60),
            ):
                selected = [r for r in group if pred(r)]
                players = [r.player for r in selected]
                buckets[label] = dict(
                    count=len(players),
                    players=players,
                    attempts=sum(r.attempts for r in selected),
                )
            annual["covered" if covered else "uncovered"] = buckets
        result[year] = annual
    return result


def row_loss(row, arm, theta):
    return mean_log_loss(predict(arm, row, theta), row)


def mean_row_loss(rows, arm, theta):
    values = [row_loss(r, arm, theta) for r in rows if r.attempts]
    return float(np.mean(values)) if values else None


def penalty(arm, theta):
    return float(0.5 * (theta * theta / spread(arm)).sum())


def coefficient_report(arm, theta):
    result = dict(
        intercept=theta[:7].tolist(),
        ipl_beta=theta[7:35].reshape(7, 4).tolist(),
    )
    pos = 35
    if arm != "A":
        result["g_ipl_z"] = float(theta[pos])
        pos += 1
    if arm in ("C", "D", "E"):
        result["external_beta"] = theta[pos : pos + 49].reshape(7, 7).tolist()
        pos += 49
    if arm == "D":
        result.update(b1_external_r=float(theta[pos]), b2_external_w=float(theta[pos + 1]))
    elif arm == "E":
        result["h_external_z"] = float(theta[pos])
    return result


def annual_report(rows, fits, scored):
    by_year = defaultdict(list)
    for s in scored:
        by_year[s.row.year].append(s)
    result = {}
    for year in TEST_YEARS:
        train = training_rows(rows, year)
        eligible = [r for r in rows if r.year == year]
        covered = [r for r in eligible if r.covered]
        test = by_year[year]
        train_losses = {}
        objectives = {}
        for arm in ARMS:
            loss = mean_row_loss(train, arm, fits[year][arm])
            train_losses[arm] = loss
            objectives[arm] = (
                None if loss is None else loss * len(train) + penalty(arm, fits[year][arm])
            )
        result[year] = dict(
            support=dict(
                train=support(train),
                eligible=support(eligible),
                covered=support(covered),
                scored=len(test),
            ),
            losses=dict(
                train=train_losses,
                train_objective=objectives,
                test=mean_columns(test, "loss"),
                unknown_test=mean_columns(test, "unknown_loss"),
                mean_run_mse_test=mean_columns(test, "mse"),
                unknown_mean_run_mse_test=mean_columns(test, "unknown_mse"),
            ),
            coefficients={arm: coefficient_report(arm, fits[year][arm]) for arm in ARMS},
        )
    return result


def donor_report(scored, fits):
    groups = defaultdict(list)
    for s in scored:
        groups[s.row.year].append(s)
    rows_out = []
    annual = {}
    for year in sorted(groups):
        values = []
        for s in groups[year]:
            donors = [
                other.row.z for other in groups[year] if other.row.player != s.row.player
            ] or [s.row.z]
            losses = []
            for z in donors:
                changed = replace(s.row, z=z)
                losses.append(row_loss(changed, "E", fits[year]["E"]))
            donor = float(np.mean(losses))
            values.append(
                (
                    donor - s.loss[ARM_INDEX["B"]],
                    donor - s.loss[ARM_INDEX["C"]],
                    donor - s.loss[ARM_INDEX["E"]],
                )
            )
            rows_out.append((year, *values[-1]))
        annual[year] = dict(
            player_seasons=len(values),
            donors=max(1, len(groups[year]) - 1),
            donor_minus_B=float(np.mean([v[0] for v in values])),
            donor_minus_C=float(np.mean([v[1] for v in values])),
            donor_minus_own_E=float(np.mean([v[2] for v in values])),
        )
    return dict(
        player_seasons=len(rows_out),
        donor_minus_B=float(np.mean([r[1] for r in rows_out])),
        donor_minus_C=float(np.mean([r[2] for r in rows_out])),
        donor_minus_own_E=float(np.mean([r[3] for r in rows_out])),
        annual=annual,
    )


def stale_report(scored, fits):
    subset = [s for s in scored if s.row.stale_z is not None]
    if not subset:
        return dict(player_seasons=0, players=0, own_E=None, stale=None, stale_minus_own=None)
    values = []
    annual = defaultdict(list)
    for s in subset:
        changed = replace(s.row, z=s.row.stale_z)
        stale = row_loss(changed, "E", fits[s.row.year]["E"])
        delta = stale - s.loss[ARM_INDEX["E"]]
        values.append((s.loss[ARM_INDEX["E"]], stale, delta))
        annual[s.row.year].append(delta)
    return dict(
        player_seasons=len(subset),
        players=len({s.row.player for s in subset}),
        own_E=float(np.mean([v[0] for v in values])),
        stale=float(np.mean([v[1] for v in values])),
        stale_minus_own=float(np.mean([v[2] for v in values])),
        annual={year: float(np.mean(v)) for year, v in sorted(annual.items())},
    )


def recent_report(scored):
    subset = [s for s in scored if 2024 <= s.row.year <= 2026]
    return dict(
        player_seasons=len(subset),
        players=len({s.row.player for s in subset}),
        attempts=sum(s.row.attempts for s in subset),
        losses=mean_columns(subset, "loss"),
        contrasts=contrast_points(subset),
    )


def cohort_report(rows):
    evaluation = evaluation_rows(rows)
    return dict(
        player_seasons=len(rows),
        players=len({r.player for r in rows}),
        seasons=len({r.year for r in rows}),
        evaluation_player_seasons=len(evaluation),
        evaluation_players=len({r.player for r in evaluation}),
        evaluation_attempts=sum(r.attempts for r in evaluation),
    )


def make_report(rows, meta, fits, scored, hashes):
    contrasts = contrast_report(scored)
    passed = bool(gate_passed(contrasts))
    return dict(
        protocol="offseason-bridge",
        classes=list(CLASSES),
        arms=list(ARMS),
        leagues=list(LEAGUES),
        seasons=list(SEASONS),
        test_years=list(TEST_YEARS),
        ipl_x_columns=list(IPL_X_NAMES),
        external_x_columns=list(X_NAMES),
        parameter_order=PARAMETER_ORDER,
        archive_end=meta["archive_end"],
        archive_years=meta["archive_years"],
        sha256=hashes,
        cohort=cohort_report(rows),
        opportunity=opportunity_report(rows),
        annual=annual_report(rows, fits, scored),
        primary=dict(
            player_seasons=len(scored),
            players=len({s.row.player for s in scored}),
            attempts=sum(s.row.attempts for s in scored),
            losses=mean_columns(scored, "loss"),
            contrasts=contrasts,
            passed=passed,
        ),
        secondary=dict(
            unknown_phase=dict(
                losses=mean_columns(scored, "unknown_loss"),
                contrasts=contrast_points(scored, "unknown_loss"),
            ),
            mean_run_mse=mean_columns(scored, "mse"),
            unknown_mean_run_mse=mean_columns(scored, "unknown_mse"),
            recent_2024_2026=recent_report(scored),
        ),
        controls=dict(donor=donor_report(scored, fits), stale=stale_report(scored, fits)),
        gate=dict(
            passed=passed,
            resamples=10000,
            seed=42,
            contrasts={key: contrasts[key] for key in ("E-B", "E-C")},
            rule="both E-B and E-C upper endpoints below zero and both points negative without 2026",
        ),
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


def exact_maybe_array(a, b, label):
    if (a is None) != (b is None):
        raise AssertionError(f"Truncation changed {label} presence")
    if a is not None:
        exact_array(a, b, label)


def compare_frozen(original, rebuilt, label):
    for name in ("player", "year", "opener", "previous_end", "r", "w"):
        exact_scalar(getattr(original, name), getattr(rebuilt, name), f"{label} {name}")
    for name in (
        "source",
        "x",
        "z",
        "stale_z",
        "ipl_x",
        "z_ipl",
        "previous_phase_counts",
        "norms",
        "values",
    ):
        exact_maybe_array(getattr(original, name), getattr(rebuilt, name), f"{label} {name}")


def truncate_archives(archives, cutoff):
    return {
        league: [
            (mid, match)
            for mid, match in archives[league]
            if day(match, -1) < cutoff
        ]
        for league in ("ipl", *LEAGUES)
    }


def prediction_defined(arm, row):
    return arm in ("A", "B") or row.covered


def audit(archives):
    rows, meta = build_rows(archives)
    require_closed(meta)
    require_annual_support(rows)
    fits = fit_years(rows)
    calendar = meta["calendar"]
    counts = defaultdict(int)
    for year in TEST_YEARS:
        cutoff = calendar[year].opener
        clipped = truncate_archives(archives, cutoff)
        clipped_calendar = make_calendar(clipped["ipl"])
        clipped_calendar[year] = Season(
            cutoff, cutoff, *frozen_norms(clipped["ipl"], cutoff)
        )
        rebuilt, _ = build_rows(clipped, calendar=clipped_calendar)
        rebuilt_fit = fit_year(rebuilt, year)
        for arm in ARMS:
            exact_array(fits[year][arm], rebuilt_fit[arm], f"theta {year} {arm}")
            counts["annual theta"] += 1
        full = {(r.player, r.year): r for r in rows}
        truncated = {(r.player, r.year): r for r in rebuilt}
        eligible = {(r.player, r.year) for r in rows if r.year == year}
        clipped_eligible = {(r.player, r.year) for r in rebuilt if r.year == year}
        if eligible != clipped_eligible:
            raise AssertionError(f"Truncation changed eligible IDs for {year}")
        if any(
            len(r.target_phase) or len(r.target_class) or len(r.target_runs)
            for r in rebuilt
            if r.year == year
        ):
            raise AssertionError(f"Truncation left current targets for {year}")
        for row in sorted((r for r in rows if r.year == year), key=lambda r: r.player):
            key = (row.player, row.year)
            if key not in truncated:
                raise AssertionError(f"Truncation lost eligible row {key}")
            frozen = truncated[key]
            compare_frozen(row, frozen, f"row {key}")
            counts["frozen input"] += 1
            counts["nonreturner input"] += int(row.attempts == 0)
            for arm in ARMS:
                if not prediction_defined(arm, row):
                    counts["uncovered external-arm skip"] += 1
                    continue
                exact_array(
                    predict(arm, row, fits[year][arm]),
                    predict(arm, frozen, rebuilt_fit[arm]),
                    f"prediction {key} {arm}",
                )
                counts["prediction"] += 1
            if row.attempts:
                changed = replace(
                    row,
                    target_phase=(row.target_phase + 1) % 3,
                    target_class=(row.target_class + 1) % 7,
                    target_runs=row.target_runs + 1.0,
                )
            else:
                changed = replace(
                    row,
                    target_phase=np.zeros(1, dtype=int),
                    target_class=np.zeros(1, dtype=int),
                    target_runs=np.zeros(1),
                )
            for arm in ARMS:
                if not prediction_defined(arm, row):
                    continue
                exact_array(
                    predict(arm, row, fits[year][arm]),
                    predict(arm, changed, fits[year][arm]),
                    f"label independence {key} {arm}",
                )
                counts["label independence"] += 1
    for name in (
        "annual theta",
        "frozen input",
        "nonreturner input",
        "prediction",
        "label independence",
        "uncovered external-arm skip",
    ):
        print(f"{name} checks: {counts[name]}")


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
    Path("offseason-bridge.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(report["passed"])


if __name__ == "__main__":
    main()
