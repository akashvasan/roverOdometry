import json
from dataclasses import replace

import numpy as np

from rover_odometry.config import ExperimentConfig, SimulationConfig, scenario_config
from rover_odometry.experiment import (
    evaluate_update2_estimators,
    run_update2_experiment,
)
from rover_odometry.monte_carlo import run_monte_carlo


def test_adaptive_fusion_detects_degradation_and_beats_fixed_fusion() -> None:
    config = replace(
        ExperimentConfig(seed=7),
        scenario=scenario_config("combined"),
    )
    _, _, estimates, metrics = evaluate_update2_estimators(config)
    adaptive = estimates["adaptive_vo_ekf"]

    assert adaptive.wheel_covariance_scale is not None
    assert adaptive.visual_covariance_scale is not None
    assert np.max(adaptive.wheel_covariance_scale) > 2.0
    assert np.max(adaptive.visual_covariance_scale) > 10.0
    assert metrics["adaptive_vo_ekf"].ate_rmse_m < metrics["fixed_vo_ekf"].ate_rmse_m


def test_update2_experiment_writes_reproducible_artifacts(tmp_path) -> None:
    config = replace(
        ExperimentConfig(seed=4),
        simulation=SimulationConfig(duration_s=4.0, dt_s=0.1),
        scenario=scenario_config("combined"),
        output_dir=tmp_path,
    )
    result = run_update2_experiment(config)

    assert {path.name for path in tmp_path.iterdir()} == {
        "metrics.json",
        "trajectories.csv",
        "trajectory_comparison.png",
        "error_comparison.png",
        "sensor_degradation.png",
        "adaptive_diagnostics.png",
    }
    payload = json.loads((tmp_path / "metrics.json").read_text())
    assert payload["scenario_config"]["name"] == "combined"
    assert set(payload["estimators"]) == set(result.estimates)


def test_small_monte_carlo_run_writes_raw_and_summary_results(tmp_path) -> None:
    config = replace(
        ExperimentConfig(seed=10),
        simulation=SimulationConfig(duration_s=3.0, dt_s=0.1),
    )
    summary = run_monte_carlo(
        config,
        trial_count=2,
        scenario_names=("nominal", "wheel_slip"),
        severities=(1.0,),
        output_dir=tmp_path,
    )

    assert {path.name for path in tmp_path.iterdir()} == {
        "trial_metrics.csv",
        "summary.json",
        "ate_summary.png",
    }
    assert summary["trial_count_per_condition"] == 2
    assert set(summary["conditions"]) == {"nominal", "wheel_slip"}
