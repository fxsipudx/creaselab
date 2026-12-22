"""Research-only consistency check between direct chase probabilities and over continuation."""

import argparse
import json
from bisect import bisect_left
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass

import numpy as np
from threadpoolctl import threadpool_limits

from cricket import load
from delivery_study import fitted
from distribution_study import DistributionHistory
from dynamic_over import compile_law
from over_dependence import attempts
from over_kernel import kernel, propagate
from over_scenarios import Prefix, panel
from score_curve import standard
from scoreboard_v2 import features, fit, history, states
from tactical_stats import lost


YEARS = range(2018, 2027)
CHECKPOINT = 14
V2_KEYS = ((1, 84), (1, 90))


@dataclass
class Candidate:
    mid: str
    day: str
    year: int
    row: tuple
    state: tuple
    runs: int
    falls: int
    terminal: bool
    settlement: int | None


def scan_over(balls, score, wickets, target):
    legal = runs = falls = 0
    terminal = bad = False
    for pos, b in enumerate(balls):
        if legal >= 6:
            bad = True
            break
        runs += b["runs"]["total"]
        falls += lost(b)
        legal += int(not {"wides", "noballs"}.intersection(b.get("extras", {})))
        if score + runs >= target or wickets + falls >= 10:
            terminal = True
            bad = pos + 1 != len(balls)
            break
    return runs, falls, legal, terminal, bad


def regulation(match):
    info = match["info"]
    if len(match["innings"]) < 2:
        return False
    first, chase = match["innings"][:2]
    return (
        info.get("overs") == 20
        and info.get("balls_per_over") == 6
        and not info["outcome"].get("method")
        and not first.get("super_over")
        and not chase.get("super_over")
        and not first.get("penalty_runs")
        and not chase.get("penalty_runs")
        and standard(match)
    )


def chase_checkpoint(match, completed=CHECKPOINT):
    """Active chase state after completed overs, validating local count structure."""
    chase = match["innings"][1]
    target = chase["target"]["runs"]
    overs = chase.get("overs", [])
    score = wickets = 0
    for number in range(completed):
        if len(overs) <= number:
            return dict(status="missing_over15")
        over = overs[number]
        balls = over.get("deliveries", [])
        if over.get("over") != number or not balls:
            return dict(status="miscount")
        runs, falls, legal, terminal, bad = scan_over(balls, score, wickets, target)
        if bad:
            return dict(status="miscount")
        if terminal:
            return dict(status="inactive_before_over15")
        if legal != 6:
            return dict(status="incomplete_before_over15")
        score, wickets = score + runs, wickets + falls
    if len(overs) <= completed:
        return dict(status="missing_over15")
    over = overs[completed]
    balls = over.get("deliveries", [])
    if over.get("over") != completed or not balls:
        return dict(status="miscount")
    runs, falls, legal, terminal, bad = scan_over(balls, score, wickets, target)
    if bad or (legal != 6 and not terminal):
        return dict(status="miscount" if bad else "incomplete_over15")
    return dict(
        status="ok",
        state=(1, 6 * completed, score, wickets, target),
        runs=runs,
        falls=falls,
        terminal=terminal,
    )


def prefix_pair_size(match, completed=CHECKPOINT):
    chase = match["innings"][1]
    state = Prefix(chase["target"]["runs"])
    try:
        for over in chase.get("overs", [])[:completed]:
            state.observe(over.get("deliveries", []))
    except (KeyError, ValueError):
        return None
    return len(state.pair)


def settlement(match):
    outcome = match["info"]["outcome"]
    winner = outcome.get("winner") or outcome.get("eliminator") or outcome.get("bowl_out")
    if not winner:
        return None
    return int(winner == match["innings"][0]["team"])


def build_rows(matches):
    h = DistributionHistory()
    return list(panel(matches, h, adjusted=False, extension=h))


def select_candidates(matches, rows):
    by_mid = {}
    duplicate = set()
    for r in rows:
        if r[10] == CHECKPOINT and r[8] > 0:
            if r[0] in by_mid:
                duplicate.add(r[0])
            by_mid[r[0]] = r
    candidates = []
    exclusions = Counter()
    for mid, m in matches:
        year = int(m["info"]["dates"][0][:4])
        if year not in YEARS:
            continue
        if not regulation(m):
            exclusions["nonstandard_target"] += 1
            continue
        found = chase_checkpoint(m)
        if found["status"] != "ok":
            exclusions[found["status"]] += 1
            continue
        if mid in duplicate:
            exclusions["miscount"] += 1
            continue
        r = by_mid.get(mid)
        if r is None:
            pair_size = prefix_pair_size(m)
            if pair_size is None:
                exclusions["miscount"] += 1
            elif pair_size != 2:
                exclusions["pair_unknown"] += 1
            else:
                exclusions["missing_panel_row"] += 1
            continue
        state = found["state"]
        direct_states = [s for s in states(m) if s[:2] == (1, 84)]
        need, left = state[4] - state[2], 10 - state[3]
        observed_falls = sum(e[5] != 0 for _, e in r[-1])
        valid = (
            len(direct_states) == 1
            and direct_states[0] == state
            and (r[1], r[2])
            == (m["info"]["dates"][0], m["info"]["dates"][-1])
            and r[4][0][0] == found["runs"]
            and observed_falls == found["falls"]
            and r[8] == need
            and r[9] == left
        )
        if not valid:
            exclusions["miscount"] += 1
        elif not r[5]:
            exclusions["unsupported"] += 1
        else:
            candidates.append(
                Candidate(
                    mid,
                    r[1],
                    year,
                    r,
                    state,
                    found["runs"],
                    found["falls"],
                    found["terminal"],
                    settlement(m),
                )
            )
    return candidates, exclusions


def delivery_law(train, actors, year):
    if not train or any(int(r[2][:4]) >= year for r in train):
        raise ValueError("Delivery training is not strictly annual")
    events, weights = kernel(Counter(e for r in train for _, e in r[-1]))
    x, y, context, _, _ = attempts(train)
    scale, model = fitted(np.column_stack((x, context[:, :6])), slice(None), y)
    base, slopes = compile_law(scale, model, actors)
    return events, weights, base, slopes


def annual_v2(matches, year):
    rows, table, _, _ = history(matches, f"{year}-01-01")
    return {key: fit(rows, key) for key in V2_KEYS}, table


def rolling_par(matches):
    totals = []
    for _, m in matches:
        if len(m["innings"]) < 2:
            continue
        outcome = m["info"]["outcome"]
        winner = outcome.get("winner") or outcome.get("eliminator") or outcome.get("bowl_out")
        target = m["innings"][1].get("target", {})
        if winner and not outcome.get("method") and target.get("overs") == 20:
            totals.append((m["info"]["dates"][-1], target["runs"] - 1))
    totals.sort(key=lambda x: x[0])
    ends = [d for d, _ in totals]
    values = [v for _, v in totals]

    def par(day):
        n = bisect_left(ends, day)
        recent = values[max(0, n - 100) : n]
        return sum(recent) / len(recent) if recent else 160.0

    return par


def v2_probabilities(model, states_, par, table):
    if not states_:
        return np.empty(0)
    x = np.asarray([features(s, par, table) for s in states_])
    return model.predict_proba(x)[:, 1]


def endpoint(state, runs, falls):
    innings, n, score, wickets, target = state
    need = target - score
    if innings != 1 or need <= 0 or wickets >= 10:
        raise ValueError("Need an active chase state")
    if runs >= need:
        return "chase_win", None
    if falls >= 10 - wickets:
        if runs == need - 1:
            return "all_out_tied", None
        if runs < need - 1:
            return "all_out_short", None
        raise ValueError("Impossible terminal chase branch")
    return "active", (innings, n + 6, score + runs, wickets + falls, target)


def continuation(joint, state, prob90):
    """Continuation moments, conditional on explicitly retained kernel mass."""
    retained = float(np.sum(joint))
    if joint.ndim != 2 or retained <= 0 or np.any(joint < 0):
        raise ValueError("Invalid branch mass")
    rows = []
    active_states = []
    for (runs, falls), mass in np.ndenumerate(joint):
        if not mass:
            continue
        kind, next_state = endpoint(state, int(runs), int(falls))
        weight = float(mass / retained)
        rows.append((weight, kind, int(runs), int(falls), next_state))
        if next_state is not None:
            active_states.append(next_state)
    active_probs = np.asarray(prob90(active_states), dtype=float)
    if active_probs.ndim == 0:
        active_probs = np.full(len(active_states), float(active_probs))
    if (
        len(active_probs) != len(active_states)
        or not np.all(np.isfinite(active_probs))
        or np.any((active_probs < 0) | (active_probs > 1))
    ):
        raise ValueError("Invalid active-branch probabilities")
    probabilities = iter(active_probs)
    low = tie = expected_runs = expected_falls = terminal_mass = 0.0
    kinds = Counter()
    for weight, kind, runs, falls, _ in rows:
        if kind == "active":
            p = float(next(probabilities))
        elif kind == "chase_win":
            p = 0.0
        elif kind == "all_out_short":
            p = 1.0
        else:
            p = None
        kinds[kind] += weight
        terminal_mass += weight * (kind != "active")
        expected_runs += weight * runs
        expected_falls += weight * falls
        if p is None:
            tie += weight
        else:
            low += weight * p
    high = low + tie
    branch_mass = float(sum(kinds.values()))
    if not np.isclose(branch_mass, 1, rtol=0, atol=1e-9):
        raise ValueError("Continuation branch mass mismatch")
    return dict(
        low=float(low),
        high=float(high),
        neutral=float(low + tie / 2),
        tie_mass=float(tie),
        terminal_mass=float(terminal_mass),
        branch_mass=branch_mass,
        expected_runs=float(expected_runs),
        expected_falls=float(expected_falls),
        branch_kind_mass={k: float(v) for k, v in sorted(kinds.items())},
    )


def score_candidate(c, law, v2, table, par):
    events, weights, base, slopes = law
    r = c.row
    joint, _, overflow = propagate(
        base,
        events,
        weights,
        r[7],
        r[8],
        r[9],
        slopes,
        6 * (20 - r[10]),
    )
    retained = float(joint.sum())
    mass_error = float(retained + overflow - 1)
    if abs(mass_error) > 1e-9 or overflow >= 1 or retained <= 0:
        raise ValueError(f"Continuation mass mismatch in {c.mid}")
    direct = float(v2_probabilities(v2[(1, 84)], [c.state], par, table)[0])
    cont = continuation(
        joint,
        c.state,
        lambda active: v2_probabilities(v2[(1, 90)], active, par, table),
    )
    low, high, neutral = cont["low"], cont["high"], cont["neutral"]
    y = c.settlement
    scored = y is not None
    return dict(
        year=c.year,
        settlement=y,
        direct=direct,
        continuation_low=low,
        continuation_high=high,
        continuation_neutral=neutral,
        difference_low=low - direct,
        difference_high=high - direct,
        difference_neutral=neutral - direct,
        absolute_neutral=abs(neutral - direct),
        terminal=c.terminal,
        actual_runs=c.runs,
        actual_falls=c.falls,
        expected_runs=cont["expected_runs"],
        expected_falls=cont["expected_falls"],
        residual_runs=c.runs - cont["expected_runs"],
        residual_falls=c.falls - cont["expected_falls"],
        tie_mass=cont["tie_mass"],
        terminal_branch_mass=cont["terminal_mass"],
        branch_mass=cont["branch_mass"],
        retained_mass=retained,
        kernel_overflow=float(overflow),
        mass_error=mass_error,
        brier_direct=(direct - y) ** 2 if scored else None,
        brier_continuation_neutral=(neutral - y) ** 2 if scored else None,
        brier_continuation_tie0=(low - y) ** 2 if scored else None,
        brier_continuation_tie1=(high - y) ** 2 if scored else None,
    )


def mean_value(rows, key):
    values = [r[key] for r in rows if r[key] is not None]
    return float(np.mean(values)) if values else None


def max_value(rows, key):
    values = [r[key] for r in rows if r[key] is not None]
    return float(max(values)) if values else None


def min_value(rows, key):
    values = [r[key] for r in rows if r[key] is not None]
    return float(min(values)) if values else None


def max_absolute(rows, key):
    values = [abs(r[key]) for r in rows if r[key] is not None]
    return float(max(values)) if values else None


def summarize(rows):
    return dict(
        support=len(rows),
        terminal_rows=sum(r["terminal"] for r in rows),
        direct_mean=mean_value(rows, "direct"),
        continuation_mean_neutral=mean_value(rows, "continuation_neutral"),
        continuation_minus_direct_mean=mean_value(rows, "difference_neutral"),
        continuation_minus_direct_interval=[
            mean_value(rows, "difference_low"),
            mean_value(rows, "difference_high"),
        ],
        continuation_minus_direct_mean_absolute=mean_value(rows, "absolute_neutral"),
        settlement_support=sum(r["settlement"] is not None for r in rows),
        brier_direct=mean_value(rows, "brier_direct"),
        brier_continuation_neutral=mean_value(rows, "brier_continuation_neutral"),
        brier_continuation_tie0=mean_value(rows, "brier_continuation_tie0"),
        brier_continuation_tie1=mean_value(rows, "brier_continuation_tie1"),
        next_over_expected_runs=mean_value(rows, "expected_runs"),
        next_over_actual_runs=mean_value(rows, "actual_runs"),
        next_over_actual_minus_expected=mean_value(rows, "residual_runs"),
        next_over_expected_wickets=mean_value(rows, "expected_falls"),
        next_over_actual_wickets=mean_value(rows, "actual_falls"),
        next_over_wickets_actual_minus_expected=mean_value(rows, "residual_falls"),
        tie_mass_mean=mean_value(rows, "tie_mass"),
        tie_mass_max=max_value(rows, "tie_mass"),
        tied_branch_rows=sum(r["tie_mass"] > 0 for r in rows),
        terminal_branch_mass_mean=mean_value(rows, "terminal_branch_mass"),
        kernel_overflow_mean=mean_value(rows, "kernel_overflow"),
        kernel_overflow_max=max_value(rows, "kernel_overflow"),
        branch_mass_min=min_value(rows, "branch_mass"),
        mass_error_max_absolute=max_absolute(rows, "mass_error"),
    )


def run(matches):
    rows = build_rows(matches)
    candidates, exclusions = select_candidates(matches, rows)
    by_year = defaultdict(list)
    for c in candidates:
        by_year[c.year].append(c)
    par = rolling_par(matches)
    v2_cache = {}
    scored = []
    for year in YEARS:
        test = by_year.get(year, [])
        if not test:
            continue
        train = [r for r in rows if int(r[2][:4]) < year]
        law = delivery_law(train, np.vstack([c.row[6] for c in test]), year)
        if year not in v2_cache:
            v2_cache[year] = annual_v2(matches, year)
        models, table = v2_cache[year]
        events, weights, bases, slopes = law
        for c, base in zip(test, bases, strict=True):
            scored.append(
                score_candidate(c, (events, weights, base, slopes), models, table, par(c.day))
            )
    yearly = {
        str(year): summarize([r for r in scored if r["year"] == year]) for year in YEARS
    }
    return dict(
        rows=len(scored),
        years=yearly,
        overall=summarize(scored),
        exclusions=dict(sorted(exclusions.items())),
        tie_convention="unknown tie branches span [0,1]; scalar means use neutral .5",
        interpretation=(
            "Descriptive research consistency only. The starter proxy is additional "
            "information, so mismatch is not proof of incoherence and agreement is not promotion."
        ),
    )


def has_over15(match):
    return len(match["innings"]) > 1 and any(
        o.get("over") == CHECKPOINT and o.get("deliveries")
        for o in match["innings"][1].get("overs", [])
    )


def chase_over15(match):
    if len(match["innings"]) < 2:
        return None
    for over in match["innings"][1].get("overs", []):
        if over.get("over") == CHECKPOINT and over.get("deliveries"):
            return over
    return None


def scramble_deliveries(balls):
    if not balls:
        raise ValueError("Missing over-15 deliveries")
    starter = balls[0].get("bowler")
    original_runs = sum(b["runs"]["total"] for b in balls)
    value = 2 if original_runs != 2 * len(balls) else 1
    for b in balls:
        b.pop("extras", None)
        b.pop("wickets", None)
        b["runs"] = dict(total=value, batter=value)
        if b is not balls[0]:
            b["bowler"] = starter
        if "batter" in b and "non_striker" in b:
            b["batter"], b["non_striker"] = b["non_striker"], b["batter"]
    if balls[0].get("bowler") != starter:
        raise ValueError("Audit changed the starter proxy")


def scramble_match(match):
    z = deepcopy(match)
    over = chase_over15(z)
    if over is None:
        raise ValueError("No second-innings over-15 audit example")
    scramble_deliveries(over["deliveries"])
    return z


def copy_chase(match):
    innings = list(match["innings"])
    if len(innings) < 2:
        raise ValueError("Audit candidate is missing a chase innings")
    chase = dict(innings[1])
    overs = list(chase.get("overs", []))
    for index, over in enumerate(overs):
        if over.get("over") == CHECKPOINT and over.get("deliveries"):
            copied = dict(over)
            copied["deliveries"] = deepcopy(over["deliveries"])
            overs[index] = copied
            break
    else:
        raise ValueError("Audit candidate is missing over 15")
    chase["overs"] = overs
    innings[1] = chase
    z = dict(match)
    z["innings"] = innings
    return z


def mutation_replay(matches, mids):
    replay = []
    target_ids = []
    for mid, m in matches:
        if mid in mids:
            z = copy_chase(m)
            replay.append((mid, z))
            target_ids.append(id(z))
        else:
            replay.append((mid, m))
    if len(target_ids) != len(mids):
        raise ValueError("Missing audit mutation copy")
    return replay, set(target_ids)


class OriginalUpdateHistory(DistributionHistory):
    def __init__(self, target_ids):
        super().__init__()
        self.target_ids = set(target_ids)
        self.original_deliveries = {}
        self.prepared_mutations = set()
        self.restored_mutations = set()

    def prepare(self, m):
        super().prepare(m)
        key = id(m)
        if key not in self.target_ids:
            return
        if key in self.prepared_mutations:
            raise ValueError("Duplicate audit mutation prepare")
        over = chase_over15(m)
        if over is None:
            raise ValueError("Audit candidate lost over 15")
        self.original_deliveries[key] = deepcopy(over["deliveries"])
        scramble_deliveries(over["deliveries"])
        self.prepared_mutations.add(key)

    def update(self, m):
        key = id(m)
        if key in self.target_ids:
            if key not in self.pending:
                self.prepare(m)
            original = self.original_deliveries.pop(key, None)
            over = chase_over15(m)
            if original is None or over is None:
                raise ValueError("Missing original audit over")
            deliveries = over["deliveries"]
            if len(deliveries) != len(original):
                raise ValueError("Audit over delivery count changed")
            for ball, original_ball in zip(deliveries, original, strict=True):
                ball.clear()
                ball.update(deepcopy(original_ball))
            self.restored_mutations.add(key)
        super().update(m)

    def validate(self):
        unreleased = self.prepared_mutations - self.restored_mutations
        if set(self.original_deliveries) != unreleased:
            raise ValueError("Audit original-over mapping mismatch")
        for key in self.prepared_mutations:
            pending = key in unreleased
            if (key in self.pending) != pending or (key in self.updates) != pending:
                raise ValueError("Audit pending history mismatch")
        return len(unreleased)


def panel_key(r):
    return (r[0], r[10], bool(r[3][0][5]))


def panel_index(rows):
    indexed = {}
    for r in rows:
        key = panel_key(r)
        if key in indexed:
            raise ValueError(f"Duplicate audit panel row {key}")
        indexed[key] = r
    return indexed


def equal_values(a, b):
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        return np.array_equal(np.asarray(a), np.asarray(b))
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(
            equal_values(x, y) for x, y in zip(a, b)
        )
    try:
        return bool(a == b)
    except (TypeError, ValueError):
        return False


def rows_equal(a, b):
    return len(a) == len(b) and all(equal_values(x, y) for x, y in zip(a, b))


def input_difference(a, b):
    for index in (0, 1, 2, 5, 7, 8, 9, 10):
        if a[index] != b[index]:
            return str(index)
    if not np.array_equal(np.asarray(a[3]), np.asarray(b[3])):
        return "3"
    if not np.array_equal(a[6], b[6]):
        return "6"
    return None


def compare_panel_inputs(before, after, mid):
    def selected(rows):
        return [
            r
            for r in rows
            if r[0] == mid and r[10] == CHECKPOINT and r[8] > 0
        ]

    left, right = selected(before), selected(after)
    if len(left) != len(right):
        raise ValueError("Over-15 panel membership changed")
    pairs = list(zip(left, right, strict=True))
    for a, b in pairs:
        difference = input_difference(a, b)
        if difference is not None:
            raise ValueError(f"Prefix input {difference} changed in {a[0]}")
    return dict(
        rows=len(pairs),
        changed_outcome_rows=sum(not equal_values(a[4], b[4]) for a, b in pairs),
        starter_preserved=True,
        invariant=True,
    )


def compare_audit_panels(before, after, candidates):
    candidate_mids = {c.mid for c in candidates}
    target_keys = {}
    for c in candidates:
        if not c.row[5] or c.row[10] != CHECKPOINT or c.row[8] <= 0:
            raise ValueError("Audit candidate is not a supported active chase row")
        key = (c.mid, CHECKPOINT, True)
        if key in target_keys:
            raise ValueError("Duplicate audit candidate")
        target_keys[key] = c
    before_index = panel_index(before)
    after_index = panel_index(after)
    target_missing = []
    input_mismatches = []
    unchanged_outcomes = []
    checked = changed = 0
    for key, c in target_keys.items():
        a = before_index.get(key)
        b = after_index.get(key)
        if a is None or b is None:
            target_missing.append(c.mid)
            continue
        checked += 1
        difference = input_difference(a, b)
        if difference is not None:
            input_mismatches.append((c.mid, difference))
        if equal_values(a[4], b[4]):
            unchanged_outcomes.append(c.mid)
        else:
            changed += 1

    keys = set(before_index) | set(after_index)
    downstream_keys = {
        key
        for key in keys
        if key[0] in candidate_mids and key[2] and key[1] > CHECKPOINT
    }
    compared_keys = sorted(keys - set(target_keys) - downstream_keys)
    missing_rows = []
    extra_rows = []
    changed_rows = []
    unaffected = future = 0
    candidate_ends = [c.row[2] for c in candidates]
    for key in compared_keys:
        a = before_index.get(key)
        b = after_index.get(key)
        if a is None:
            extra_rows.append(key)
            continue
        if b is None:
            missing_rows.append(key)
            continue
        if not rows_equal(a, b):
            changed_rows.append(key)
            continue
        unaffected += 1
        if key[0] not in candidate_mids and any(
            a[1] > end for end in candidate_ends
        ):
            future += 1

    def few(values):
        return ", ".join(str(v) for v in values[:5])

    problems = []
    if target_missing:
        problems.append(f"missing target rows {few(target_missing)}")
    if input_mismatches:
        problems.append(f"prefix inputs changed {few(input_mismatches)}")
    if unchanged_outcomes:
        problems.append(f"outcomes unchanged {few(unchanged_outcomes)}")
    if missing_rows:
        problems.append(f"unaffected rows missing {few(missing_rows)}")
    if extra_rows:
        problems.append(f"unexpected rows {few(extra_rows)}")
    if changed_rows:
        problems.append(f"unaffected rows changed {few(changed_rows)}")
    if checked != len(candidates):
        problems.append(f"checked {checked}/{len(candidates)} supported candidates")
    if changed != checked:
        problems.append(f"changed outcomes for {changed}/{checked} checked candidates")
    if problems:
        raise ValueError("Audit panel mismatch: " + "; ".join(problems))
    return dict(
        rows=checked,
        changed_outcome_rows=changed,
        unchanged_outcome_rows=checked - changed,
        unaffected_rows_checked=unaffected,
        downstream_rows_excluded=len(downstream_keys),
        future_rows_checked=future,
        baseline_rows=len(before),
        replay_rows=len(after),
        starter_preserved=True,
        invariant=True,
    )


def annual_training_audit(rows):
    report = []
    for year in YEARS:
        train = [r for r in rows if int(r[2][:4]) < year]
        test = [r for r in rows if int(r[1][:4]) == year]
        if not test:
            continue
        through = max((r[2] for r in train), default="")
        report.append(
            dict(
                year=year,
                train_rows=len(train),
                test_rows=len(test),
                max_train_end=through,
                strict=bool(through < f"{year}-01-01"),
            )
        )
    return dict(strict=all(f["strict"] for f in report), folds=report)


def audit(matches):
    before = build_rows(matches)
    candidates, exclusions = select_candidates(matches, before)
    if not candidates:
        raise ValueError("No supported chase audit candidates")
    candidate_mids = {c.mid for c in candidates}
    replay, target_ids = mutation_replay(matches, candidate_mids)
    replay_history = OriginalUpdateHistory(target_ids)
    after = list(panel(replay, replay_history, adjusted=False, extension=replay_history))
    if len(replay_history.prepared_mutations) != len(target_ids):
        raise ValueError("Not every audit mutation was prepared")
    pending_mutations = replay_history.validate()
    comparison = compare_audit_panels(before, after, candidates)
    checked = comparison["rows"]
    if (
        checked != len(candidates)
        or comparison["changed_outcome_rows"] != len(candidates)
    ):
        raise ValueError("Not every supported chase audit candidate changed outcome")
    return dict(
        prefix_invariance=dict(
            comparison,
            supported_candidates=len(candidates),
            checked_candidates=checked,
            candidate_matches=len(candidate_mids),
            all_supported_checked=checked == len(candidates),
            outcomes_changed=comparison["changed_outcome_rows"] == len(candidates),
            history_prepared=len(replay_history.prepared_mutations),
            history_releases=len(replay_history.restored_mutations),
            history_pending=pending_mutations,
        ),
        annual_training=annual_training_audit(before),
        exclusions=dict(sorted(exclusions.items())),
        note="Structural audit only; no continuation probabilities or settlement scores computed.",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", action="store_true")
    args = parser.parse_args()
    matches = load("ipl_json.zip")
    with threadpool_limits(1):
        result = audit(matches) if args.audit else run(matches)
    print(json.dumps(result, allow_nan=False, indent=2))
