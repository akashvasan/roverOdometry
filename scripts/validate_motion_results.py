#!/usr/bin/env python3
"""Audit a completed study and reproduce trial zero in every family/condition cell."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_ROOT / ".cache" / "matplotlib"))
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np

from rover_odometry.config import AdaptiveConfig, ExperimentConfig, FilterConfig, SensorConfig, SimulationConfig, scenario_config
from rover_odometry.experiment import evaluate_update2_estimators
from rover_odometry.monte_carlo import ESTIMATOR_ORDER
from rover_odometry.motion_statistics import trial_seeds


def audit(output_dir: Path) -> dict:
    manifest = json.loads((output_dir / "run_manifest.json").read_text())
    summary = json.loads((output_dir / "summary.json").read_text())
    rows = list(csv.DictReader((output_dir / "trial_metrics.csv").open()))
    if manifest["status"] != "complete":
        raise ValueError("study is not complete")
    for name, digest in manifest["source_sha256"].items():
        assert hashlib.sha256((PROJECT_ROOT / "src" / "rover_odometry" / name).read_bytes()).hexdigest() == digest, name
    count = manifest["trials_per_family_condition"]
    expected_cells = len(manifest["trajectory_families"]) * len(manifest["scenarios"]) * len(manifest["severities"])
    groups = defaultdict(list)
    pairs = defaultdict(dict)
    for row in rows:
        groups[(row["trajectory_family"], row["condition"])].append(row)
        assert row["estimator"] not in pairs[row["trial_id"]]
        pairs[row["trial_id"]][row["estimator"]] = row
        trajectory_seed, sensor_seed = trial_seeds(int(row["base_seed"]), row["trajectory_family"],
            row["scenario"], float(row["severity"]), int(row["trial"]))
        assert (trajectory_seed, sensor_seed) == (int(row["trajectory_seed"]), int(row["sensor_seed"]))
        assert row["numerical_failure"] == "False"
        expected_failure = float(row["ate_rmse_m"]) > 5 or float(row["relative_final_drift_percent"]) > 20
        assert (row["failure"] == "True") == expected_failure
    assert len(groups) == expected_cells
    assert len(rows) == expected_cells * count * 4 == summary["total_estimator_runs"]
    assert len(pairs) == expected_cells * count == summary["total_paired_trials"]
    for pair in pairs.values():
        assert set(pair) == set(ESTIMATOR_ORDER)
        for name in ("trajectory_seed", "sensor_seed", "trajectory_parameters", "path_length_m", "initial_pose"):
            assert len({r[name] for r in pair.values()}) == 1
    for (family, condition), selected in groups.items():
        assert Counter(r["estimator"] for r in selected) == {e: count for e in ESTIMATOR_ORDER}
        assert {int(r["trial"]) for r in selected} == set(range(count))
        cell = summary["condition_trajectory_family"][family][condition]
        for estimator in ESTIMATOR_ORDER:
            observed = [r for r in selected if r["estimator"] == estimator]
            ate = np.array([float(r["ate_rmse_m"]) for r in observed])
            stats = cell["estimators"][estimator]
            np.testing.assert_allclose([stats["ate_rmse_m"]["mean"], stats["ate_rmse_m"]["median"], stats["ate_rmse_m"]["p95"]],
                                       [ate.mean(), np.median(ate), np.percentile(ate, 95)], rtol=1e-13)
            assert stats["failure_rate"] == np.mean([r["failure"] == "True" for r in observed])
        fixed = [r for r in selected if r["estimator"] == "fixed_vo_ekf"]
        difference = np.array([float(r["ate_rmse_m"]) - float(pairs[r["trial_id"]]["adaptive_vo_ekf"]["ate_rmse_m"]) for r in fixed])
        relative = 100*difference/np.maximum([float(r["ate_rmse_m"]) for r in fixed], 1e-12)
        np.testing.assert_allclose(cell["paired"]["absolute_improvement_m"]["mean"], difference.mean(), rtol=1e-13)
        np.testing.assert_allclose(cell["paired"]["relative_improvement_percent"]["mean"], relative.mean(), rtol=1e-13)

    saved = manifest["base_config"]
    base = ExperimentConfig(seed=saved["seed"], simulation=SimulationConfig(**saved["simulation"]),
                            sensors=SensorConfig(**saved["sensors"]), filter=FilterConfig(**saved["filter"]),
                            adaptive=AdaptiveConfig(**saved["adaptive"]))
    maximum_difference = 0.0
    reproduced = 0
    for selected in groups.values():
        row = next(r for r in selected if r["trial"] == "0")
        config = replace(base, seed=int(row["sensor_seed"]), trajectory_family=row["trajectory_family"],
                         trajectory_seed=int(row["trajectory_seed"]),
                         scenario=scenario_config(row["scenario"], float(row["severity"])))
        truth, _, _, metrics = evaluate_update2_estimators(config)
        assert truth.metadata["trajectory_parameters"] == json.loads(row["trajectory_parameters"])
        assert truth.metadata["path_length_m"] == float(row["path_length_m"])
        for estimator, metric in metrics.items():
            recorded = pairs[row["trial_id"]][estimator]
            for name, value in metric.to_dict().items():
                if value is None:
                    assert recorded[name] == ""
                else:
                    delta = abs(value - float(recorded[name]))
                    maximum_difference = max(maximum_difference, delta)
                    np.testing.assert_allclose(value, float(recorded[name]), rtol=1e-12, atol=1e-12)
        reproduced += 1
    result = {"passed": True, "family_condition_cells": expected_cells,
              "trials_per_cell": count, "paired_trials": len(pairs), "metric_rows": len(rows),
              "reproduced_paired_trials": reproduced, "reproduced_estimator_runs": reproduced * 4,
              "maximum_reproduced_metric_difference": maximum_difference,
              "checks": ["source hashes", "full grid and trial indices", "seed derivation", "shared metadata",
                         "finite metrics on reproduction", "failure flags", "cell statistics", "paired arithmetic",
                         "trial-zero reproduction in every cell"]}
    (output_dir / "validation_audit.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.output_dir), indent=2))
