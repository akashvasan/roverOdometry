"""End-to-end orchestration and artifact export."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from .config import ExperimentConfig
from .estimators import (
    wheel_imu_ekf,
    wheel_imu_vo_ekf,
    wheel_only_dead_reckoning,
)
from .metrics import MetricSummary, calculate_metrics
from .models import GroundTruth, PoseEstimate, SensorMeasurements
from .plotting import (
    plot_position_error,
    plot_sensor_measurements,
    plot_trajectory,
    plot_yaw_error,
    plot_adaptive_diagnostics,
    plot_update2_errors,
    plot_update2_measurements,
    plot_update2_trajectories,
)
from .sensors import simulate_sensors
from .simulation import generate_ground_truth


@dataclass(frozen=True)
class ExperimentResult:
    truth: GroundTruth
    measurements: SensorMeasurements
    wheel_only: PoseEstimate
    wheel_imu_ekf: PoseEstimate
    metrics: dict[str, MetricSummary]
    output_dir: Path


@dataclass(frozen=True)
class Update2ExperimentResult:
    truth: GroundTruth
    measurements: SensorMeasurements
    estimates: dict[str, PoseEstimate]
    metrics: dict[str, MetricSummary]
    output_dir: Path


def _write_metrics(
    output_path: Path,
    config: ExperimentConfig,
    measurements: SensorMeasurements,
    metrics: dict[str, MetricSummary],
    truth: GroundTruth,
) -> None:
    payload = {
        "seed": config.seed,
        "trajectory": truth.metadata,
        "duration_s": config.simulation.duration_s,
        "dt_s": config.simulation.dt_s,
        "simulation_config": asdict(config.simulation),
        "sensor_config": asdict(config.sensors),
        "filter_config": asdict(config.filter),
        "scenario_config": asdict(config.scenario),
        "adaptive_config": asdict(config.adaptive),
        "simulated_imu_bias_rps": measurements.imu_bias_rps,
        "estimators": {name: summary.to_dict() for name, summary in metrics.items()},
    }
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_trajectories(
    output_path: Path,
    truth: GroundTruth,
    measurements: SensorMeasurements,
    wheel: PoseEstimate,
    fused: PoseEstimate,
) -> None:
    headers = [
        "time_s",
        "truth_x_m",
        "truth_y_m",
        "truth_yaw_rad",
        "truth_velocity_mps",
        "truth_yaw_rate_rps",
        "wheel_velocity_mps",
        "wheel_yaw_rate_rps",
        "imu_yaw_rate_rps",
        "wheel_only_x_m",
        "wheel_only_y_m",
        "wheel_only_yaw_rad",
        "wheel_imu_ekf_x_m",
        "wheel_imu_ekf_y_m",
        "wheel_imu_ekf_yaw_rad",
    ]
    columns = [
        truth.time_s,
        truth.x_m,
        truth.y_m,
        truth.yaw_rad,
        truth.velocity_mps,
        truth.yaw_rate_rps,
        measurements.wheel_velocity_mps,
        measurements.wheel_yaw_rate_rps,
        measurements.imu_yaw_rate_rps,
        wheel.x_m,
        wheel.y_m,
        wheel.yaw_rad,
        fused.x_m,
        fused.y_m,
        fused.yaw_rad,
    ]
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(np.column_stack(columns))


def run_experiment(config: ExperimentConfig | None = None) -> ExperimentResult:
    """Run one deterministic baseline experiment and save its artifacts."""

    config = config or ExperimentConfig()
    output_dir = Path(config.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(config.seed)
    truth = generate_ground_truth(config.simulation, config.trajectory_family, config.trajectory_seed)
    measurements = simulate_sensors(truth, config.sensors, rng, config.scenario)
    initial_pose = (truth.x_m[0], truth.y_m[0], truth.yaw_rad[0])
    wheel = wheel_only_dead_reckoning(measurements, initial_pose)
    fused = wheel_imu_ekf(
        measurements,
        initial_pose,
        filter_config=config.filter,
        sensor_config=config.sensors,
    )
    metrics = {
        "wheel_only": calculate_metrics(truth, wheel),
        "wheel_imu_ekf": calculate_metrics(truth, fused),
    }

    _write_metrics(output_dir / "metrics.json", config, measurements, metrics, truth)
    _write_trajectories(
        output_dir / "trajectories.csv", truth, measurements, wheel, fused
    )
    plot_trajectory(
        truth, wheel, fused, metrics, str(output_dir / "trajectory_comparison.png")
    )
    plot_position_error(
        truth, wheel, fused, str(output_dir / "position_error.png")
    )
    plot_yaw_error(truth, wheel, fused, str(output_dir / "yaw_error.png"))
    plot_sensor_measurements(
        truth, measurements, str(output_dir / "sensor_measurements.png")
    )

    return ExperimentResult(
        truth=truth,
        measurements=measurements,
        wheel_only=wheel,
        wheel_imu_ekf=fused,
        metrics=metrics,
        output_dir=output_dir,
    )


def evaluate_update2_estimators(
    config: ExperimentConfig,
) -> tuple[
    GroundTruth,
    SensorMeasurements,
    dict[str, PoseEstimate],
    dict[str, MetricSummary],
]:
    """Evaluate all four estimators on one paired sensor realization."""

    rng = np.random.default_rng(config.seed)
    truth = generate_ground_truth(config.simulation, config.trajectory_family, config.trajectory_seed)
    measurements = simulate_sensors(truth, config.sensors, rng, config.scenario)
    initial_pose = (truth.x_m[0], truth.y_m[0], truth.yaw_rad[0])
    estimates = {
        "wheel_only": wheel_only_dead_reckoning(measurements, initial_pose),
        "wheel_imu_ekf": wheel_imu_ekf(
            measurements,
            initial_pose,
            filter_config=config.filter,
            sensor_config=config.sensors,
        ),
        "fixed_vo_ekf": wheel_imu_vo_ekf(
            measurements,
            initial_pose,
            filter_config=config.filter,
            sensor_config=config.sensors,
        ),
        "adaptive_vo_ekf": wheel_imu_vo_ekf(
            measurements,
            initial_pose,
            filter_config=config.filter,
            sensor_config=config.sensors,
            adaptive_config=config.adaptive,
        ),
    }
    degradation_mask = (
        measurements.wheel_degraded
        | measurements.visual_degraded
        | measurements.imu_degraded
    )
    metrics = {
        name: calculate_metrics(truth, estimate, degradation_mask)
        for name, estimate in estimates.items()
    }
    return truth, measurements, estimates, metrics


def _write_update2_trajectories(
    output_path: Path,
    truth: GroundTruth,
    measurements: SensorMeasurements,
    estimates: dict[str, PoseEstimate],
) -> None:
    headers = [
        "time_s",
        "truth_x_m",
        "truth_y_m",
        "truth_yaw_rad",
        "truth_velocity_mps",
        "truth_yaw_rate_rps",
        "wheel_velocity_mps",
        "wheel_yaw_rate_rps",
        "imu_yaw_rate_rps",
        "vo_velocity_mps",
        "vo_yaw_rate_rps",
        "vo_quality",
        "vo_available",
        "wheel_degraded",
        "visual_degraded",
        "imu_degraded",
    ]
    columns: list[np.ndarray] = [
        truth.time_s,
        truth.x_m,
        truth.y_m,
        truth.yaw_rad,
        truth.velocity_mps,
        truth.yaw_rate_rps,
        measurements.wheel_velocity_mps,
        measurements.wheel_yaw_rate_rps,
        measurements.imu_yaw_rate_rps,
        measurements.vo_velocity_mps,
        measurements.vo_yaw_rate_rps,
        measurements.vo_quality,
        measurements.vo_available.astype(int),
        measurements.wheel_degraded.astype(int),
        measurements.visual_degraded.astype(int),
        measurements.imu_degraded.astype(int),
    ]
    for name, estimate in estimates.items():
        headers.extend((f"{name}_x_m", f"{name}_y_m", f"{name}_yaw_rad"))
        columns.extend((estimate.x_m, estimate.y_m, estimate.yaw_rad))
    adaptive = estimates["adaptive_vo_ekf"]
    for field_name in (
        "wheel_degradation_score",
        "visual_degradation_score",
        "wheel_covariance_scale",
        "visual_covariance_scale",
    ):
        headers.append(field_name)
        values = getattr(adaptive, field_name)
        if values is None:
            raise ValueError(f"missing adaptive diagnostic: {field_name}")
        columns.append(values)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(np.column_stack(columns))


def run_update2_experiment(
    config: ExperimentConfig | None = None,
) -> Update2ExperimentResult:
    """Run one complete four-estimator Update 2 comparison and save artifacts."""

    config = config or ExperimentConfig(output_dir=Path("results/update2"))
    output_dir = Path(config.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    truth, measurements, estimates, metrics = evaluate_update2_estimators(config)

    _write_metrics(output_dir / "metrics.json", config, measurements, metrics, truth)
    _write_update2_trajectories(
        output_dir / "trajectories.csv", truth, measurements, estimates
    )
    plot_update2_trajectories(
        truth,
        estimates,
        metrics,
        str(output_dir / "trajectory_comparison.png"),
    )
    plot_update2_errors(
        truth,
        estimates,
        measurements,
        str(output_dir / "error_comparison.png"),
    )
    plot_update2_measurements(
        truth,
        measurements,
        str(output_dir / "sensor_degradation.png"),
    )
    plot_adaptive_diagnostics(
        estimates["adaptive_vo_ekf"],
        measurements,
        str(output_dir / "adaptive_diagnostics.png"),
    )
    return Update2ExperimentResult(
        truth=truth,
        measurements=measurements,
        estimates=estimates,
        metrics=metrics,
        output_dir=output_dir,
    )
