"""Out-of-year diagnostic for revisions between frozen scoreboard checkpoints."""

import argparse
import json
import math
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from cricket import load
from scoreboard import POINTS, panel, replay, scores as scoreboard_scores


TEST_YEARS = tuple(range(2020, 2027))
LEGAL_POINTS = {"first6": 36, "first10": 60, "first15": 90,
                "chase6": 36, "chase10": 60, "chase15": 90}
STATE_FEATURES = (
    "p_now",
    "logit_p_now",
    "score",
    "wickets",
    "balls_left",
    "target_or_zero",
    "runs_to_tie_or_zero",
    "required_rate_or_zero",
)
EXTRA_FEATURES = (
    "window_runs",
    "window_wickets",
    "window_legal",
    "pair_vacancies",
    "pair_faced_low",
    "pair_faced_high",
    "bowler_top_overs",
    "bowler_second_overs",
)
ARMS = ("zero", "state", "augmented")
CONTRASTS = {
    "augmented_minus_zero": (2, 0),
    "state_minus_zero": (1, 0),
    "augmented_minus_state": (2, 1),
}


@dataclass(frozen=True)
class Snapshot:
    legal: int
    score: int
    wickets: int
    deliveries: int
    features: dict


@dataclass(frozen=True)
class InningsScan:
    legal: int
    score: int
    wickets: int
    post: int
    checkpoints: dict
    end: Snapshot
    declared_miscounted_overs: int = 0


@dataclass(frozen=True)
class Transition:
    year: int
    mid: str
    origin: str
    target_point: str
    p_now: float
    p_next: float
    y: int
    terminal: bool
    state: dict
    x_state: tuple
    x_augmented: tuple
    innings: int
    deliveries: int
    pred_state: float = None
    pred_augmented: float = None

    @property
    def delta(self):
        return self.p_next - self.p_now

    @property
    def early(self):
        return self.terminal and self.origin != "chase15"


def wicket_events(ball):
    events = ball.get("wickets", []) or []
    return [events] if isinstance(events, dict) else list(events)


def counted_wickets(ball):
    return sum(
        w.get("kind") not in ("retired hurt", "retired not out")
        for w in wicket_events(ball)
    )


def extras(ball):
    return ball.get("extras", {}) or {}


def legal_delivery(ball):
    return not {"wides", "noballs"}.intersection(extras(ball))


def faced_delivery(ball):
    return "wides" not in extras(ball)


def player(ball, key):
    if key == "batter" and "batter" not in ball:
        return ball["batsman"]
    return ball[key]


def make_snapshot(events, legal, score, wickets, faced, bowled):
    positions = [i for i, event in enumerate(events) if event["legal"]]
    start = positions[-13] + 1 if len(positions) > 12 else 0
    window = events[start:]
    if events:
        last = events[-1]["ball"]
        outs = {w.get("player_out") for w in wicket_events(last)}
        pair = []
        for key in ("batter", "non_striker"):
            name = player(last, key)
            if name not in outs and name not in pair:
                pair.append(name)
        vacancies = 2 - len(pair)
        values = sorted(faced.get(p, 0) for p in pair) + [0] * vacancies
        low, high = sorted(values)
    else:
        vacancies = 2
        low = high = 0
    workload = sorted(bowled.values(), reverse=True)
    features = dict(
        window_runs=sum(e["ball"]["runs"]["total"] for e in window),
        window_wickets=sum(counted_wickets(e["ball"]) for e in window),
        window_legal=sum(e["legal"] for e in window),
        pair_vacancies=vacancies,
        pair_faced_low=low,
        pair_faced_high=high,
        bowler_top_overs=(workload[0] if workload else 0) / 6,
        bowler_second_overs=(workload[1] if len(workload) > 1 else 0) / 6,
    )
    return Snapshot(legal, score, wickets, len(events), features)


def scan_innings(inn, *, first=False, target=None, enforce_terminal=True):
    over_validation = validate_overs(inn)
    end_legal = 120 + over_validation["end_offset"]
    score = inn.get("penalty_runs", {}).get("pre", 0)
    wickets = legal = 0
    faced = Counter()
    bowled = Counter()
    events = []
    checkpoints = {}
    terminal_at = None
    for over in inn.get("overs", []):
        for ball in over.get("deliveries", []):
            score += ball["runs"]["total"]
            wickets += counted_wickets(ball)
            legal_now = legal_delivery(ball)
            if legal_now:
                legal += 1
                bowled[player(ball, "bowler")] += 1
            if faced_delivery(ball):
                faced[player(ball, "batter")] += 1
            events.append(
                dict(ball=ball, legal=legal_now, score=score,
                     wickets=wickets, legal_count=legal)
            )
            if terminal_at is None:
                terminal = (
                    legal >= end_legal or wickets >= 10
                    if first
                    else target is not None
                    and (score >= target or wickets >= 10 or legal >= end_legal)
                )
                if terminal:
                    terminal_at = len(events) - 1
            if legal_now and legal in (36, 60, 90):
                checkpoints[legal] = make_snapshot(
                    events, legal, score, wickets, faced, bowled
                )
    if enforce_terminal and terminal_at is not None and terminal_at != len(events) - 1:
        raise ValueError("Archive continues after innings termination")
    return InningsScan(
        legal,
        score,
        wickets,
        inn.get("penalty_runs", {}).get("post", 0),
        checkpoints,
        make_snapshot(events, legal, score, wickets, faced, bowled),
        declared_miscounted_overs=over_validation["count"],
    )


def live_positions(match):
    return [
        i for i, innings in enumerate(match.get("innings", []))
        if not innings.get("super_over")
    ]


def live_innings(match):
    return [match["innings"][i] for i in live_positions(match)]


def miscount_declarations(inn):
    declared = inn.get("miscounted_overs", {}) or {}
    if not isinstance(declared, dict):
        raise ValueError("Invalid miscounted overs declaration")
    result = {}
    for key, value in declared.items():
        try:
            number = int(key)
        except (TypeError, ValueError):
            raise ValueError("Invalid miscounted over number") from None
        balls = value.get("balls") if isinstance(value, dict) else None
        if type(balls) is not int or balls < 1 or number in result:
            raise ValueError("Invalid miscounted over declaration")
        result[number] = balls
    return result


def validate_overs(inn):
    overs = inn.get("overs", [])
    declared = miscount_declarations(inn)
    matched = set()
    end_offset = 0
    for pos, over in enumerate(overs):
        if over.get("over") != pos:
            raise ValueError("Nonsequential over in raw archive")
        legal = sum(legal_delivery(b) for b in over.get("deliveries", []))
        if pos in declared:
            expected = declared[pos]
            if legal != expected:
                raise ValueError("Miscounted over declaration mismatch in raw archive")
            matched.add(pos)
            end_offset += expected - 6
        elif legal > 6 or (legal < 6 and pos + 1 < len(overs)):
            raise ValueError("Incomplete over continues in raw archive")
    if len(matched) != len(declared):
        raise ValueError("Miscounted over declaration without matching over")
    return dict(count=len(matched), end_offset=end_offset)


def scan_match(match, *, enforce_terminal=True):
    innings = live_innings(match)[:2]
    scans = []
    if not innings:
        return scans
    first = scan_innings(
        innings[0], first=True, enforce_terminal=enforce_terminal
    )
    scans.append(first)
    if len(innings) > 1:
        target = first.score + first.post + 1
        enforce = enforce_terminal and not match["info"].get("outcome", {}).get("method")
        scans.append(
            scan_innings(
                innings[1], target=target, enforce_terminal=enforce
            )
        )
    return scans


def expected_states(match):
    scans = scan_match(match)
    expected = {}
    explained = Counter()
    if not scans:
        return scans, expected, explained
    first = scans[0]
    for legal, point in ((36, "first6"), (60, "first10"), (90, "first15")):
        if first.legal >= legal:
            if legal not in first.checkpoints:
                raise ValueError("Raw first-innings checkpoint count is inconsistent")
            s = first.checkpoints[legal]
            expected[point] = dict(
                point=point, score=s.score, wickets=s.wickets,
                target=None, limit=120,
            )
        else:
            explained["first_innings_end_before_" + point] += 1
    target = first.score + first.post + 1
    if first.legal >= 120 or first.wickets >= 10 or len(scans) > 1:
        expected["break"] = dict(
            point="break", score=0, wickets=0, target=target, limit=120
        )
    if len(scans) > 1:
        chase = scans[1]
        for legal, point in ((36, "chase6"), (60, "chase10"), (90, "chase15")):
            if chase.legal >= legal:
                if legal not in chase.checkpoints:
                    raise ValueError("Raw chase checkpoint count is inconsistent")
                s = chase.checkpoints[legal]
                if s.score < target and s.wickets < 10:
                    expected[point] = dict(
                        point=point, score=s.score, wickets=s.wickets,
                        target=target, limit=120,
                    )
                else:
                    explained["chase_settled_on_" + point] += 1
            else:
                explained["chase_end_before_" + point] += 1
    return scans, expected, explained


def reconcile(match, points):
    scans, expected, explained = expected_states(match)
    actual = {point: row["state"] for point, row in points.items()}
    if set(actual) != set(expected):
        missing = sorted(set(expected) - set(actual))
        extra = sorted(set(actual) - set(expected))
        raise ValueError(f"Unexplained checkpoint mismatch: missing={missing} extra={extra}")
    for point, state in expected.items():
        if actual[point] != state:
            raise ValueError(f"Raw archive state mismatch at {point}")
    return scans, explained


def logit(p):
    p = min(max(p, 1e-15), 1 - 1e-15)
    return math.log(p / (1 - p))


def state_vector(state, p):
    point = state["point"]
    elapsed = 0 if point == "break" else 6 * int(point[5:])
    left = state["limit"] - elapsed
    target = state["target"]
    active = target is not None
    return (
        p,
        logit(p),
        state["score"],
        state["wickets"],
        left,
        target if active else 0,
        target - 1 - state["score"] if active else 0,
        (target - state["score"]) / left if active else 0,
    )


def feature_vectors(state, p, snapshot):
    base = state_vector(state, p)
    extra = tuple(snapshot.features[k] for k in EXTRA_FEATURES)
    return base, base + extra


def transition_features(row, snapshot):
    if isinstance(row, dict):
        return feature_vectors(row["state"], row["p"], snapshot)
    return feature_vectors(row.state, row.p_now, snapshot)


def snapshot_at(scans, origin):
    if origin == "break":
        if not scans:
            raise ValueError("Missing first innings for break")
        return scans[0].end, 0
    innings = 0 if origin.startswith("first") else 1
    legal = LEGAL_POINTS[origin]
    if len(scans) <= innings or legal not in scans[innings].checkpoints:
        raise ValueError(f"Missing raw snapshot for replayed {origin}")
    return scans[innings].checkpoints[legal], innings


def raw_outcome(match):
    innings = live_innings(match)
    if not innings:
        return None
    outcome = match["info"].get("outcome", {})
    winner = (
        outcome.get("winner")
        or outcome.get("eliminator")
        or outcome.get("bowl_out")
    )
    return None if not winner else int(winner == innings[0]["team"])


def archive_counts(matches, panels):
    counts = Counter()
    years = defaultdict(Counter)
    for mid, match in matches:
        year = int(match["info"]["dates"][0][:4])
        if not 2018 <= year <= 2026:
            continue
        y = raw_outcome(match)
        adjusted = bool(match["info"].get("outcome", {}).get("method"))
        represented = (year, mid) in panels
        scans = scan_match(match)
        reached = bool(
            scans
            and (
                scans[0].checkpoints
                or scans[0].legal >= 120
                or scans[0].wickets >= 10
                or len(scans) > 1
            )
        )
        if not represented and reached:
            raise ValueError(f"Archive match reached a checkpoint absent from replay: {mid}")
        miscounted_overs = sum(s.declared_miscounted_overs for s in scans)
        for c in (counts, years[year]):
            c["archive_matches"] += 1
            c["replay_matches"] += int(represented)
            c["without_checkpoint"] += int(not represented)
            c["method_adjusted"] += int(adjusted)
            c["unresolved"] += int(y is None)
            c["declared_miscounted_overs"] += miscounted_overs
    return counts, years


def build_transitions(matches, rows):
    lookup = dict(matches)
    panels = panel(rows)
    counts, years = archive_counts(matches, panels)
    records = []
    included = adjusted = unresolved = 0
    checkpoint_explanations = Counter()
    for (year, mid), points in sorted(panels.items()):
        if mid not in lookup:
            raise ValueError(f"Replay id absent from raw archive: {mid}")
        match = lookup[mid]
        scans, explained = reconcile(match, points)
        checkpoint_explanations.update(explained)
        meta = {(r["y"], r["adjusted"], r["first"], r["id"], r["year"]) for r in points.values()}
        if len(meta) != 1:
            raise ValueError(f"Inconsistent replay metadata for {mid}")
        (y, is_adjusted, first, _, _), = meta
        if not live_innings(match) or first != live_innings(match)[0]["team"]:
            raise ValueError(f"First batting metadata mismatch for {mid}")
        if year != int(match["info"]["dates"][0][:4]):
            raise ValueError(f"Year metadata mismatch for {mid}")
        if raw_outcome(match) != y or bool(match["info"].get("outcome", {}).get("method")) != is_adjusted:
            raise ValueError(f"Outcome metadata mismatch for {mid}")
        years[year]["transitions_available"] += len(points)
        adjusted += int(is_adjusted)
        unresolved += int(y is None)
        if is_adjusted or y is None:
            continue
        included += 1
        years[year]["included_matches"] += 1
        for index, origin in enumerate(POINTS):
            if origin not in points:
                continue
            target_point = "result"
            p_next = float(y)
            terminal = True
            for later in POINTS[index + 1:]:
                if later in points:
                    target_point = later
                    p_next = points[later]["p"]
                    terminal = False
                    break
            snapshot, innings = snapshot_at(scans, origin)
            row = points[origin]
            x_state, x_augmented = transition_features(row, snapshot)
            records.append(
                Transition(
                    year=year,
                    mid=mid,
                    origin=origin,
                    target_point=target_point,
                    p_now=row["p"],
                    p_next=float(p_next),
                    y=y,
                    terminal=terminal,
                    state=row["state"],
                    x_state=x_state,
                    x_augmented=x_augmented,
                    innings=innings,
                    deliveries=snapshot.deliveries,
                )
            )
            years[year]["transitions"] += 1
            years[year]["early_settlements"] += int(terminal and origin != "chase15")
    for key, value in dict(
        replay_matches=len(panels),
        included_matches=included,
        excluded_replay_matches=len(panels) - included,
        excluded_method_adjusted=adjusted,
        excluded_unresolved=unresolved,
        transitions=len(records),
    ).items():
        counts[key] = value
    counts["checkpoint_explanations"] = dict(sorted(checkpoint_explanations.items()))
    counts["by_year"] = {
        str(year): dict(sorted(counter.items())) for year, counter in sorted(years.items())
    }
    return records, counts


def matrix(rows, arm):
    return np.array([r.x_state if arm == "state" else r.x_augmented for r in rows])


def fit_model(train, arm):
    x = matrix(train, arm)
    y = np.array([r.delta for r in train])
    return make_pipeline(StandardScaler(), Ridge(alpha=100)).fit(x, y)


def fit_year(rows, year):
    fits = {}
    tests = {}
    for origin in POINTS:
        train = [r for r in rows if r.origin == origin and r.year < year]
        test = [r for r in rows if r.origin == origin and r.year == year]
        if not test:
            continue
        if not train:
            raise ValueError(f"No prior-year training rows for {origin} in {year}")
        fits[origin] = {
            arm: fit_model(train, arm) for arm in ("state", "augmented")
        }
        tests[origin] = test
    return fits, tests


def apply_year(fits, tests):
    scored = []
    for origin in POINTS:
        test = tests.get(origin)
        if not test:
            continue
        state = fits[origin]["state"].predict(matrix(test, "state"))
        augmented = fits[origin]["augmented"].predict(matrix(test, "augmented"))
        if not np.all(np.isfinite(state)) or not np.all(np.isfinite(augmented)):
            raise ValueError("Nonfinite ridge prediction")
        for r, ps, pa in zip(test, state, augmented, strict=True):
            scored.append(
                replace(r, pred_state=float(ps), pred_augmented=float(pa))
            )
    return sorted(scored, key=lambda r: (r.year, r.mid, POINTS.index(r.origin)))


def predict_year(rows, year):
    fits, tests = fit_year(rows, year)
    return apply_year(fits, tests)


def annual_predictions(rows, years=TEST_YEARS):
    scored = []
    for year in years:
        batch = predict_year(rows, year)
        if not batch:
            raise ValueError(f"No test transitions in {year}")
        scored.extend(batch)
    return scored


def revision_values(r):
    return np.array(
        [
            r.delta**2,
            (r.pred_state - r.delta) ** 2,
            (r.pred_augmented - r.delta) ** 2,
        ]
    )


def brier_values(r):
    state = min(1, max(0, r.p_now + r.pred_state))
    augmented = min(1, max(0, r.p_now + r.pred_augmented))
    return np.array(
        [
            (r.p_now - r.y) ** 2,
            (state - r.y) ** 2,
            (augmented - r.y) ** 2,
        ]
    )


def match_means(rows, values, origins=None):
    groups = defaultdict(list)
    for r in rows:
        if origins is None or r.origin in origins:
            groups[(r.year, r.mid)].append(values(r))
    if not groups:
        raise ValueError("No grouped transitions")
    keys = sorted(groups)
    means = np.stack([np.mean(np.stack(groups[k]), axis=0) for k in keys])
    sizes = [len(groups[k]) for k in keys]
    return keys, means, sizes


def paired_contrasts(keys, means):
    years = np.array([year for year, _ in keys])
    names = list(CONTRASTS)
    delta = np.column_stack(
        [means[:, a] - means[:, b] for a, b in CONTRASTS.values()]
    )
    rng = np.random.default_rng(42)
    draws = np.zeros((10000, len(names)))
    for year in sorted(set(years)):
        idx = np.flatnonzero(years == year)
        sample = rng.integers(len(idx), size=(10000, len(idx)))
        draws += delta[idx[sample]].sum(axis=1)
    draws /= len(keys)
    lo, hi = np.quantile(draws, [0.025, 0.975], axis=0)
    result = {}
    for i, name in enumerate(names):
        annual = {
            str(year): float(delta[years == year, i].mean())
            for year in sorted(set(years))
        }
        early = years < 2026
        result[name] = dict(
            mean=float(delta[:, i].mean()),
            ci95=[float(lo[i]), float(hi[i])],
            without_2026=float(delta[early, i].mean()) if np.any(early) else None,
            annual=annual,
        )
    return result


def metric_report(rows, values, origins, *, metric, gate=False):
    selected = [r for r in rows if r.origin in origins]
    keys, means, sizes = match_means(rows, values, set(origins))
    contrasts = paired_contrasts(keys, means)
    if gate:
        primary = contrasts["augmented_minus_zero"]
        primary["passed"] = bool(
            primary["ci95"][1] < 0
            and primary["without_2026"] is not None
            and primary["without_2026"] < 0
        )
    return dict(
        metric=metric,
        matches=len(keys),
        transitions=len(selected),
        mean_transitions_per_match=sum(sizes) / len(sizes),
        arm_means=dict(zip(ARMS, means.mean(axis=0).tolist(), strict=True)),
        contrasts=contrasts,
    )


def transition_descriptives(rows, scored):
    test = Counter((r.year, r.mid, r.origin) for r in scored)
    result = {}
    for origin in POINTS:
        group = [r for r in rows if r.origin == origin]
        if not group:
            continue
        deltas = np.array([r.delta for r in group])
        targets = Counter(r.target_point for r in group)
        result[origin] = dict(
            support=len(group),
            matches=len({(r.year, r.mid) for r in group}),
            test_support=sum(
                1 for r in group if (r.year, r.mid, r.origin) in test
            ),
            terminal_targets=sum(r.terminal for r in group),
            early_settlements=sum(r.early for r in group),
            mean_revision=float(deltas.mean()),
            mean_absolute_revision=float(np.abs(deltas).mean()),
            targets=dict(sorted(targets.items())),
        )
    return result


def annual_descriptives(rows):
    result = {}
    for year in range(2018, 2027):
        group = [r for r in rows if r.year == year]
        if not group:
            continue
        deltas = np.array([r.delta for r in group])
        result[str(year)] = dict(
            matches=len({r.mid for r in group}),
            transitions=len(group),
            early_settlements=sum(r.early for r in group),
            mean_revision=float(deltas.mean()),
            mean_absolute_revision=float(np.abs(deltas).mean()),
            evaluation="test" if year in TEST_YEARS else "warmup",
        )
    return result


def verify_replay(archive, saved):
    matches = load(archive)
    rows, *_ = replay(matches)
    reference = json.loads(Path(saved).read_text())
    if not rows or rows != reference:
        raise ValueError("Frozen scoreboard replay does not exactly match saved predictions")
    headline = scoreboard_scores(rows)
    if headline["matches"] != 601 or f"{headline['log_loss']:.9f}" != "0.543723945":
        raise ValueError("Frozen scoreboard headline mismatch")
    return matches, rows, headline


def run(matches, rows, headline):
    transitions, counts = build_transitions(matches, rows)
    scored = annual_predictions(transitions)
    nonterminal = tuple(p for p in POINTS if p != "chase15")
    primary = metric_report(
        scored, revision_values, nonterminal, metric="revision_mse", gate=True
    )
    secondary = {
        "nonterminal": metric_report(
            scored, brier_values, nonterminal, metric="brier"
        ),
        "chase15_result": metric_report(
            scored, brier_values, ("chase15",), metric="brier"
        ),
    }
    return dict(
        protocol="forecast-consistency",
        diagnostic_only=True,
        adoption=False,
        exploratory_note=(
            "Earlier chase10 bins were seen during development only and were not used "
            "to select this protocol."
        ),
        parity=dict(
            exact_saved_replay=True,
            metadata_included=True,
            rows=len(rows),
            headline=headline,
        ),
        counts=counts,
        evaluation=dict(
            descriptive_years=list(range(2018, 2027)),
            warmup_years=[2018, 2019],
            test_years=list(TEST_YEARS),
            training="previous completed calendar years only",
        ),
        features=dict(
            state=list(STATE_FEATURES),
            augmented_append=list(EXTRA_FEATURES),
            ridge="separate standardized Ridge(alpha=100) per origin",
        ),
        primary=primary,
        secondary=secondary,
        transitions=transition_descriptives(transitions, scored),
        annual=annual_descriptives(transitions),
        passed=primary["contrasts"]["augmented_minus_zero"]["passed"],
    )


def flatten_deliveries(match):
    positions = []
    innings = live_innings(match)[:2]
    for logical, inn in enumerate(innings):
        flat = 0
        for over_pos, over in enumerate(inn.get("overs", [])):
            for ball_pos, ball in enumerate(over.get("deliveries", [])):
                positions.append((logical, flat, over_pos, ball_pos, ball))
                flat += 1
    return positions


def cut_innings(inn, count):
    out = {k: v for k, v in inn.items() if k != "overs"}
    overs = []
    legal_counts = {}
    used = 0
    for over in inn.get("overs", []):
        if used >= count:
            break
        deliveries = []
        for ball in over.get("deliveries", []):
            if used >= count:
                break
            deliveries.append(ball)
            used += 1
        if deliveries:
            overs.append({**over, "deliveries": deliveries})
            legal_counts[over.get("over")] = sum(
                legal_delivery(b) for b in deliveries
            )
    declared = inn.get("miscounted_overs")
    if declared:
        kept = {}
        for key, value in declared.items():
            try:
                number = int(key)
            except (TypeError, ValueError):
                kept[key] = value
            else:
                expected = value.get("balls") if isinstance(value, dict) else None
                if type(expected) is not int:
                    kept[key] = value
                elif legal_counts.get(number) == expected:
                    kept[key] = value
        if kept:
            out["miscounted_overs"] = kept
        else:
            out.pop("miscounted_overs", None)
    out["overs"] = overs
    return out


def truncate_match(match, innings, count):
    positions = live_positions(match)
    if innings >= len(positions):
        raise ValueError("Bad truncation innings")
    target = positions[innings]
    out = deepcopy(match)
    kept = out["innings"][: target + 1]
    kept[target] = cut_innings(kept[target], count)
    out["innings"] = kept
    return out


def mutate_delivery(match, innings, flat):
    out = deepcopy(match)
    for logical, n, over_pos, ball_pos, ball in flatten_deliveries(out):
        if logical == innings and n == flat:
            ball["runs"]["total"] += 1
            return out
    raise ValueError("Mutation delivery absent")


def mutate_future(match, innings, count):
    future = [
        x for x in flatten_deliveries(match)
        if x[0] > innings or (x[0] == innings and x[1] >= count)
    ]
    if not future:
        return None
    logical, flat, *_ = future[0]
    return mutate_delivery(match, logical, flat)


def feature_snapshot(match, origin):
    scans = scan_match(match, enforce_terminal=False)
    snapshot, _ = snapshot_at(scans, origin)
    return snapshot


def prefix_audit(matches, transitions):
    lookup = dict(matches)
    checks = Counter()
    used = set()
    for origin in POINTS:
        case = None
        for r in sorted((x for x in transitions if x.origin == origin),
                        key=lambda x: (x.year, x.mid)):
            match = lookup[r.mid]
            if r.deliveries and mutate_future(match, r.innings, r.deliveries) is not None:
                case = r
                break
        if case is None:
            raise ValueError(f"No mutable real prefix audit case for {origin}")
        match = lookup[case.mid]
        base = feature_snapshot(match, origin).features
        truncated = truncate_match(match, case.innings, case.deliveries)
        if feature_snapshot(truncated, origin).features != base:
            raise ValueError(f"Future truncation changed {origin} features")
        future = mutate_future(match, case.innings, case.deliveries)
        if feature_snapshot(future, origin).features != base:
            raise ValueError(f"Future mutation changed {origin} features")
        changed = mutate_delivery(match, case.innings, case.deliveries - 1)
        mutated = feature_snapshot(changed, origin).features
        if mutated == base or mutated["window_runs"] != base["window_runs"] + 1:
            raise ValueError(f"Prefix mutation did not change {origin} features")
        snapshot, _ = snapshot_at(scan_match(match, enforce_terminal=False), origin)
        before = transition_features(case, snapshot)
        moved = replace(
            case,
            p_next=1 - case.p_next,
            y=1 - case.y,
            target_point="result",
            terminal=True,
        )
        after = transition_features(moved, snapshot)
        if before != after:
            raise ValueError(f"Target or eligibility field entered {origin} features")
        used.add(origin)
        checks["truncation"] += 1
        checks["future_mutation"] += 1
        checks["prefix_mutation"] += 1
        checks["target_exclusion"] += 1
    checks["origins"] = len(used)
    return dict(checks)


def isolation_audit(transitions):
    checks = 0
    worst = 0.0
    for year in TEST_YEARS:
        fits, tests = fit_year(transitions, year)
        base = apply_year(fits, tests)
        if not base:
            raise ValueError(f"No scored transitions for isolation audit in {year}")
        poisoned = []
        for r in transitions:
            if r.year >= year:
                poisoned.append(
                    replace(
                        r,
                        p_next=1 - r.p_next,
                        x_state=tuple(v + 1 for v in r.x_state),
                        x_augmented=tuple(v + 1 for v in r.x_augmented),
                    )
                )
            else:
                poisoned.append(r)
        poisoned_fits, poisoned_tests = fit_year(poisoned, year)
        if set(fits) != set(poisoned_fits) or set(tests) != set(poisoned_tests):
            raise ValueError(f"Annual isolation changed support for {year}")
        mutated = apply_year(poisoned_fits, tests)
        if len(base) != len(mutated):
            raise ValueError(f"Annual isolation changed support for {year}")
        for old, new in zip(base, mutated, strict=True):
            if (old.year, old.mid, old.origin) != (new.year, new.mid, new.origin):
                raise ValueError(f"Annual isolation changed ordering for {year}")
            worst = max(
                worst,
                abs(old.pred_state - new.pred_state),
                abs(old.pred_augmented - new.pred_augmented),
            )
            checks += 2
    if worst > 1e-15:
        raise ValueError(f"Annual isolation failed: {worst}")
    return dict(prediction_checks=checks, years=len(TEST_YEARS), max_difference=worst)


def audit(matches, rows):
    transitions, counts = build_transitions(matches, rows)
    result = dict(
        counts=counts,
        prefix=prefix_audit(matches, transitions),
        annual_isolation=isolation_audit(transitions),
    )
    result["checks"] = (
        result["prefix"]["truncation"]
        + result["prefix"]["future_mutation"]
        + result["prefix"]["prefix_mutation"]
        + result["prefix"]["target_exclusion"]
        + result["annual_isolation"]["prediction_checks"]
    )
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--archive", type=Path, default=Path("ipl_json.zip"))
    parser.add_argument(
        "--predictions",
        type=Path,
        default=Path("scoreboard-results/ipl/predictions.json"),
    )
    parser.add_argument("--out", type=Path, default=Path("forecast-consistency.json"))
    args = parser.parse_args()
    with threadpool_limits(1):
        matches, rows, headline = verify_replay(args.archive, args.predictions)
        if args.audit:
            print(json.dumps(audit(matches, rows), indent=2, allow_nan=False))
            return
        report = run(matches, rows, headline)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(dict(passed=report["passed"], primary=report["primary"]["contrasts"]["augmented_minus_zero"])))


if __name__ == "__main__":
    main()
