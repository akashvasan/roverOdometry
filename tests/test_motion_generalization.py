import csv
import json
from dataclasses import replace

import numpy as np
import pytest

from rover_odometry import experiment
from rover_odometry.config import ExperimentConfig, SensorConfig, SimulationConfig, scenario_config
from rover_odometry.estimators import wheel_imu_vo_ekf
from rover_odometry.motion_generalization import run_motion_generalization
from rover_odometry.motion_statistics import summarize_group, trial_seeds
from rover_odometry.sensors import simulate_sensors
from rover_odometry.simulation import TRAJECTORY_FAMILIES, generate_ground_truth, wrap_angle


@pytest.mark.parametrize("family", TRAJECTORY_FAMILIES)
def test_trajectory_determinism_variation_and_physics(family):
    cfg = SimulationConfig()
    a = generate_ground_truth(cfg, family, 123)
    b = generate_ground_truth(cfg, family, 123)
    c = generate_ground_truth(cfg, family, 124)
    assert np.array_equal(a.x_m, b.x_m)
    assert np.array_equal(a.yaw_rad, b.yaw_rad)
    assert not np.allclose(a.x_m, c.x_m)
    assert a.metadata == b.metadata
    assert a.metadata["path_length_m"] > 1
    assert a.metadata["trajectory_seed"] == 123
    for field in ("x_m", "y_m", "yaw_rad", "velocity_mps", "yaw_rate_rps"):
        assert np.isfinite(getattr(a, field)).all()
        assert len(getattr(a, field)) == 1201
    assert np.all(a.velocity_mps >= 0)
    assert np.max(a.velocity_mps) < 0.85
    assert np.max(np.abs(a.yaw_rate_rps)) <= 0.45
    distance = np.hypot(np.diff(a.x_m), np.diff(a.y_m))
    np.testing.assert_allclose(distance, a.velocity_mps[:-1] * cfg.dt_s, atol=1e-13)
    np.testing.assert_allclose(wrap_angle(np.diff(a.yaw_rad)), a.yaw_rate_rps[:-1] * cfg.dt_s, atol=1e-13)


def test_family_differentiation_and_exact_legacy_profile():
    cfg = SimulationConfig()
    a = generate_ground_truth(cfg)
    b = generate_ground_truth(cfg, "mixed_reference")
    np.testing.assert_array_equal(a.x_m, b.x_m)
    t = a.time_s
    v = 0.46 + 0.055*np.sin(2*np.pi*t/18) + 0.025*np.sin(2*np.pi*t/7.5)
    w = 0.055*np.sin(2*np.pi*t/22)
    w += np.where((t >= 12) & (t < 20), 0.105, 0)
    w += np.where((t >= 32) & (t < 41), -0.13, 0)
    w += np.where((t >= 49) & (t < 55), 0.085, 0)
    np.testing.assert_array_equal(a.velocity_mps, v)
    np.testing.assert_array_equal(a.yaw_rate_rps, w)
    straight = generate_ground_truth(cfg, "straight", 5)
    turning = generate_ground_truth(cfg, "tight_turns", 5)
    assert np.sqrt(np.mean((straight.x_m-turning.x_m)**2 + (straight.y_m-turning.y_m)**2)) > 1


def test_sensor_random_stream_is_independent_of_trajectory_seed():
    cfg = SensorConfig()
    truths = [generate_ground_truth(SimulationConfig(), "s_turn", seed) for seed in (1, 2)]
    measurements = [simulate_sensors(t, cfg, np.random.default_rng(99), scenario_config("combined")) for t in truths]
    a, b = measurements
    assert a.imu_bias_rps == b.imu_bias_rps
    np.testing.assert_array_equal(a.vo_available, b.vo_available)
    np.testing.assert_array_equal(a.vo_quality, b.vo_quality)
    np.testing.assert_allclose(a.imu_yaw_rate_rps-truths[0].yaw_rate_rps,
                               b.imu_yaw_rate_rps-truths[1].yaw_rate_rps, atol=1e-15)
    available = a.vo_available
    np.testing.assert_allclose((a.vo_velocity_mps-truths[0].velocity_mps)[available],
                               (b.vo_velocity_mps-truths[1].velocity_mps)[available], atol=1e-15)
    # Wheel slip multiplies truth, so remove both nominal scale and slip profile.
    profile = np.zeros(len(a.time_s))
    profile[a.wheel_degraded] = 0.70 + 0.30*np.sin(np.linspace(0, np.pi, a.wheel_degraded.sum()))**2
    scale = 1 + cfg.wheel_velocity_scale_error + 0.32*profile
    np.testing.assert_allclose(a.wheel_velocity_mps-truths[0].velocity_mps*scale,
                               b.wheel_velocity_mps-truths[1].velocity_mps*scale, atol=1e-15)


def test_all_estimators_receive_same_measurement_object(monkeypatch):
    seen = []
    for name in ("wheel_only_dead_reckoning", "wheel_imu_ekf", "wheel_imu_vo_ekf"):
        original = getattr(experiment, name)
        def wrapper(measurements, *args, _original=original, **kwargs):
            seen.append(measurements)
            return _original(measurements, *args, **kwargs)
        monkeypatch.setattr(experiment, name, wrapper)
    _, measurements, _, _ = experiment.evaluate_update2_estimators(
        ExperimentConfig(simulation=SimulationConfig(duration_s=3, dt_s=0.1)))
    assert len(seen) == 4
    assert all(m is measurements for m in seen)


def test_adaptation_cannot_read_oracle_fields():
    cfg = ExperimentConfig(scenario=scenario_config("combined"))
    truth = generate_ground_truth(cfg.simulation, "s_turn", 44)
    m = simulate_sensors(truth, cfg.sensors, np.random.default_rng(8), cfg.scenario)
    class NoOracle:
        def __getattr__(self, name):
            if name in {"wheel_degraded", "visual_degraded", "imu_degraded", "imu_bias_rps"}:
                raise AssertionError(f"Oracle access: {name}")
            return getattr(m, name)
    e = wheel_imu_vo_ekf(NoOracle(), (0, 0, 0), cfg.filter, cfg.sensors, cfg.adaptive)
    assert np.mean(e.wheel_covariance_scale[m.wheel_degraded]) > 2
    assert np.mean(e.visual_covariance_scale[m.visual_degraded]) > 5
    np.testing.assert_allclose(e.covariance, e.covariance.transpose(0, 2, 1), atol=1e-12)
    assert np.linalg.eigvalsh(e.covariance).min() > -1e-10


def test_motion_grid_reproducibility_and_paired_statistics(tmp_path):
    cfg = ExperimentConfig(seed=52, simulation=SimulationConfig(duration_s=3, dt_s=0.1))
    summary = run_motion_generalization(cfg, 2, ("nominal", "combined"), (0.5, 1.0),
                                        tmp_path, ("straight", "s_turn"))
    rows = list(csv.DictReader((tmp_path/"trial_metrics.csv").open()))
    assert len(rows) == 2*2*2*2*4
    assert summary["total_paired_trials"] == 16
    assert json.loads((tmp_path/"run_manifest.json").read_text())["status"] == "complete"
    assert len(summary["conditions"]) == 4
    for family in ("straight", "s_turn"):
        assert len(summary["condition_trajectory_family"][family]) == 4
        for cell in summary["condition_trajectory_family"][family].values():
            assert cell["paired"]["trial_count"] == 2
            assert len(cell["paired"]["absolute_mean_improvement_ci95_m"]) == 2
    row = rows[0]
    ts, ss = trial_seeds(cfg.seed, row["trajectory_family"], row["scenario"], float(row["severity"]), int(row["trial"]))
    assert ts == int(row["trajectory_seed"]) and ss == int(row["sensor_seed"])
    _, _, _, metrics = experiment.evaluate_update2_estimators(replace(
        cfg, seed=ss, trajectory_family=row["trajectory_family"], trajectory_seed=ts,
        scenario=scenario_config(row["scenario"], float(row["severity"]))))
    assert metrics[row["estimator"]].ate_rmse_m == float(row["ate_rmse_m"])
    with pytest.raises(FileExistsError):
        run_motion_generalization(cfg, 1, ("nominal",), (1.0,), tmp_path)
    # Test arithmetic independently with artificial known paired differences.
    numeric_rows = []
    for row in rows:
        r = dict(row)
        for name in metrics["wheel_only"].to_dict():
            r[name] = float(row[name]) if row[name] else None
        r["failure"] = row["failure"] == "True"
        r["ate_rmse_m"] = 1.0 if r["estimator"] == "adaptive_vo_ekf" else 2.0
        numeric_rows.append(r)
    paired = summarize_group(numeric_rows, "known")["paired"]
    assert paired["absolute_mean_improvement_ci95_m"] == [1.0, 1.0]
    assert paired["relative_mean_improvement_ci95_percent"] == [50.0, 50.0]
    assert paired["relative_improvement_percent"]["median"] == 50.0


def test_seed_scheme_stable_and_domain_separated():
    a = trial_seeds(7, "straight", "nominal", 1.0, 0)
    assert a == trial_seeds(7, "straight", "nominal", 1, 0)
    assert a[0] != a[1]
    assert a != trial_seeds(7, "straight", "combined", 1.0, 0)
    assert a != trial_seeds(7, "s_turn", "nominal", 1.0, 0)


@pytest.mark.parametrize("kwargs", [{"trajectory_family": "invalid"}])
def test_invalid_trajectory_rejected(kwargs):
    with pytest.raises(ValueError):
        generate_ground_truth(SimulationConfig(), **kwargs)
