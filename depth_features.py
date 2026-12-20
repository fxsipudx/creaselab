from math import log1p
from progression_fit import _features

DEFAULT = (0.5, 0.0, 0.0)
DEPTH_NAMES = ("role_pace_sum", "role_safety_sum", "best_role_pace")


def _add_depth(out, dkey, ekey, waiting, profs, over, base):
    wp = [profs.get(pid, DEFAULT) for pid in waiting]
    vals = (
        sum(r * p * 10.0 for r, p, _ in wp),
        sum(r * s * 100.0 for r, _, s in wp),
        max((r * p * 10.0 for r, p, _ in wp), default=0.0),
    )
    contexts = (
        ("over", over / 20.0),
        ("chase_required", base["chase_required_runs_per_ball"]),
        ("waiting", len(waiting) / 9.0),
    )
    for name, val in zip(DEPTH_NAMES, vals):
        out[f"{dkey}:{name}"] = val
    for name, val in zip(DEPTH_NAMES, vals):
        for cname, cval in contexts:
            out[f"{ekey}:{name}_x_{cname}"] = val * cval


def augment(row, extra, profiles, shuffled):
    mid, year, base, bat_id, _, _, _, y = row
    partner_id, partner_faced, partner_runs, waiting, over, team_runs = extra
    out = {k: v for k, v in _features(row).items() if k[0] in "AIFRW"}
    pr, pp, ps = profiles.get(partner_id, DEFAULT)
    sr, sp, ss = profiles.get(bat_id, DEFAULT)
    out.update(
        {
            "C:partner_faced_log1p": log1p(partner_faced),
            "C:partner_runs_log1p": log1p(partner_runs),
            "C:partner_role": pr,
            "C:partner_pace_x10": pp * 10.0,
            "C:partner_safety_x100": ps * 100.0,
            "T:striker_role": sr,
            "T:striker_pace_x10": sp * 10.0,
            "T:striker_safety_x100": ss * 100.0,
        }
    )
    wprofiles = [profiles.get(pid, DEFAULT) for pid in waiting]
    out["G:waiting_count"] = len(waiting)
    out["G:waiting_role_sum"] = sum(r for r, _, _ in wprofiles)
    _add_depth(out, "D", "E", waiting, profiles, over, base)
    _add_depth(out, "H", "J", waiting, shuffled, over, base)
    return mid, year, out, y, team_runs


MODELS = {"A": "A", "B": "AIFRW", "striker": "AIFRWT", "C": "AIFRWTC"}
MODELS["role"] = MODELS["C"] + "G"
MODELS["D"] = MODELS["role"] + "D"
MODELS["E"] = MODELS["role"] + "DE"
MODELS["shuffled"] = MODELS["role"] + "HJ"
