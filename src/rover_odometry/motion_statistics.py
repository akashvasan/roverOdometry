"""Paired, stratified summaries for the motion-generalization experiment."""

from __future__ import annotations

import hashlib
import json

import numpy as np

from .monte_carlo import ESTIMATOR_ORDER, _numeric_metric_names, _summarize


def stable_seed(*parts: object) -> int:
    """Versioned SHA-256 seed, independent of Python hash and iteration order."""
    payload = json.dumps(["motion-v1", *parts], separators=(",", ":"), allow_nan=False)
    return int.from_bytes(hashlib.sha256(payload.encode()).digest()[:8], "big")


def trial_seeds(base_seed: int, family: str, scenario: str, severity: float,
                trial: int) -> tuple[int, int]:
    key = (base_seed, family, scenario, float(severity).hex(), trial)
    return stable_seed("trajectory", *key), stable_seed("sensor", *key)


def _bootstrap_ci(values: np.ndarray, strata: list[np.ndarray], seed: int,
                  repetitions: int = 2000) -> list[float]:
    """Percentile CI for the mean, resampling paired trials within each cell."""
    rng = np.random.default_rng(seed)
    sums = np.zeros(repetitions)
    for indices in strata:
        draws = rng.integers(0, len(indices), size=(repetitions, len(indices)))
        sums += values[indices][draws].sum(axis=1)
    return np.percentile(sums / len(values), [2.5, 97.5]).tolist()


def summarize_group(rows: list[dict], key: str) -> dict:
    estimators = {}
    for estimator in ESTIMATOR_ORDER:
        selected = [row for row in rows if row["estimator"] == estimator]
        estimators[estimator] = {
            **{name: _summarize(row[name] for row in selected)
               for name in _numeric_metric_names()},
            "trial_count": len(selected),
            "failure_rate": float(np.mean([row["failure"] for row in selected])),
        }
    fixed = {row["trial_id"]: row for row in rows if row["estimator"] == "fixed_vo_ekf"}
    adaptive = {row["trial_id"]: row for row in rows if row["estimator"] == "adaptive_vo_ekf"}
    if fixed.keys() != adaptive.keys():
        raise ValueError("unmatched fixed/adaptive trials")
    pairs = [(row, adaptive[trial_id]) for trial_id, row in fixed.items()]
    f = np.array([a["ate_rmse_m"] for a, _ in pairs])
    a = np.array([b["ate_rmse_m"] for _, b in pairs])
    difference = f - a
    relative = 100 * difference / np.maximum(f, 1e-12)
    cells = list(dict.fromkeys((r["condition"], r["trajectory_family"]) for r, _ in pairs))
    strata = [np.array([i for i, (r, _) in enumerate(pairs)
                       if (r["condition"], r["trajectory_family"]) == cell]) for cell in cells]
    paired = {
        "trial_count": len(pairs),
        "fixed_ate_m": _summarize(f),
        "adaptive_ate_m": _summarize(a),
        "absolute_improvement_m": _summarize(difference),
        "relative_improvement_percent": _summarize(relative),
        "absolute_mean_improvement_ci95_m": _bootstrap_ci(difference, strata, stable_seed("bootstrap", key)),
        "relative_mean_improvement_ci95_percent": _bootstrap_ci(relative, strata, stable_seed("bootstrap", key)),
        "ratio_of_means_improvement_percent": float(100 * (f.mean() - a.mean()) / max(f.mean(), 1e-12)),
        "adaptive_win_rate": float(np.mean(difference > 0)),
        "fixed_failure_rate": estimators["fixed_vo_ekf"]["failure_rate"],
        "adaptive_failure_rate": estimators["adaptive_vo_ekf"]["failure_rate"],
    }
    return {"estimators": estimators, "paired": paired,
            "adaptive_ate_improvement_percent": paired["relative_improvement_percent"]}


def summarize_records(records: list[dict]) -> dict:
    conditions = list(dict.fromkeys(row["condition"] for row in records))
    families = list(dict.fromkeys(row["trajectory_family"] for row in records))
    result = {"conditions": {}, "trajectory_families": {}, "condition_trajectory_family": {}}
    for condition in conditions:
        selected = [row for row in records if row["condition"] == condition]
        result["conditions"][condition] = {
            "scenario": selected[0]["scenario"], "severity": selected[0]["severity"],
            **summarize_group(selected, condition),
        }
    for family in families:
        selected = [row for row in records if row["trajectory_family"] == family]
        result["trajectory_families"][family] = summarize_group(selected, family)
        result["condition_trajectory_family"][family] = {
            condition: summarize_group([r for r in selected if r["condition"] == condition],
                                       f"{family}/{condition}") for condition in conditions
        }
    result["overall"] = summarize_group(records, "overall")
    result["estimators"] = result["overall"]["estimators"]
    cells = [{"trajectory_family": family, "condition": condition,
              **group["paired"]}
             for family, groups in result["condition_trajectory_family"].items()
             for condition, group in groups.items()]
    result["best_cell"] = max(cells, key=lambda c: c["relative_improvement_percent"]["mean"])
    result["worst_cell"] = min(cells, key=lambda c: c["relative_improvement_percent"]["mean"])
    result["consistency"] = {
        condition: {
            "family_count": len(families),
            "families_with_positive_mean_difference": sum(
                result["condition_trajectory_family"][family][condition]["paired"]["absolute_improvement_m"]["mean"] > 0
                for family in families),
            "families_with_positive_ci95": sum(
                result["condition_trajectory_family"][family][condition]["paired"]["absolute_mean_improvement_ci95_m"][0] > 0
                for family in families),
        } for condition in conditions
    }
    nominal = [row for row in records if row["scenario"] == "nominal"]
    result["nominal"] = summarize_group(nominal, "nominal") if nominal else None
    return result
