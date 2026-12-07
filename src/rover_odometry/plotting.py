"""Presentation-ready plots for the baseline experiment."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from .metrics import (
    MetricSummary,
    position_error_series,
    yaw_error_series,
)
from .models import GroundTruth, PoseEstimate, SensorMeasurements

COLORS = {
    "truth": "#172554",
    "wheel": "#dc2626",
    "ekf": "#059669",
    "imu": "#7c3aed",
    "fixed_vo": "#2563eb",
    "adaptive": "#d97706",
}

ESTIMATOR_COLORS = {
    "wheel_only": COLORS["wheel"],
    "wheel_imu_ekf": COLORS["ekf"],
    "fixed_vo_ekf": COLORS["fixed_vo"],
    "adaptive_vo_ekf": COLORS["adaptive"],
}


def _finish_figure(figure: plt.Figure, output_path: str) -> None:
    figure.tight_layout()
    figure.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(figure)


def plot_trajectory(
    truth: GroundTruth,
    wheel: PoseEstimate,
    fused: PoseEstimate,
    metrics: dict[str, MetricSummary],
    output_path: str,
) -> None:
    figure, axis = plt.subplots(figsize=(8.5, 6.0))
    axis.plot(truth.x_m, truth.y_m, color=COLORS["truth"], linewidth=2.6, label="Ground truth")
    axis.plot(wheel.x_m, wheel.y_m, color=COLORS["wheel"], linewidth=1.5, label="Wheel only")
    axis.plot(fused.x_m, fused.y_m, color=COLORS["ekf"], linewidth=1.8, label="Wheel + IMU EKF")
    axis.scatter(truth.x_m[0], truth.y_m[0], color="#111827", marker="o", s=55, label="Start", zorder=5)
    axis.scatter(truth.x_m[-1], truth.y_m[-1], color="#111827", marker="X", s=75, label="Finish", zorder=5)
    axis.set_title("Synthetic Rover Trajectory")
    axis.set_xlabel("x position (m)")
    axis.set_ylabel("y position (m)")
    axis.set_aspect("equal", adjustable="datalim")
    axis.grid(True, alpha=0.25)
    axis.legend(loc="best")
    annotation = (
        f"ATE RMSE\n"
        f"Wheel: {metrics['wheel_only'].ate_rmse_m:.3f} m\n"
        f"EKF: {metrics['wheel_imu_ekf'].ate_rmse_m:.3f} m"
    )
    axis.text(
        0.02,
        0.02,
        annotation,
        transform=axis.transAxes,
        fontsize=9,
        verticalalignment="bottom",
        bbox={"boxstyle": "round", "facecolor": "white", "alpha": 0.9},
    )
    _finish_figure(figure, output_path)


def plot_position_error(
    truth: GroundTruth,
    wheel: PoseEstimate,
    fused: PoseEstimate,
    output_path: str,
) -> None:
    figure, axis = plt.subplots(figsize=(8.5, 4.8))
    axis.plot(
        truth.time_s,
        position_error_series(truth, wheel),
        color=COLORS["wheel"],
        linewidth=1.5,
        label="Wheel only",
    )
    axis.plot(
        truth.time_s,
        position_error_series(truth, fused),
        color=COLORS["ekf"],
        linewidth=1.8,
        label="Wheel + IMU EKF",
    )
    axis.set_title("Position Error Over Time")
    axis.set_xlabel("time (s)")
    axis.set_ylabel("2-D position error (m)")
    axis.set_ylim(bottom=0.0)
    axis.grid(True, alpha=0.25)
    axis.legend()
    _finish_figure(figure, output_path)


def plot_yaw_error(
    truth: GroundTruth,
    wheel: PoseEstimate,
    fused: PoseEstimate,
    output_path: str,
) -> None:
    figure, axis = plt.subplots(figsize=(8.5, 4.8))
    axis.plot(
        truth.time_s,
        np.degrees(yaw_error_series(truth, wheel)),
        color=COLORS["wheel"],
        linewidth=1.5,
        label="Wheel only",
    )
    axis.plot(
        truth.time_s,
        np.degrees(yaw_error_series(truth, fused)),
        color=COLORS["ekf"],
        linewidth=1.8,
        label="Wheel + IMU EKF",
    )
    axis.axhline(0.0, color="#64748b", linewidth=0.9)
    axis.set_title("Heading Error Over Time")
    axis.set_xlabel("time (s)")
    axis.set_ylabel("yaw error (degrees)")
    axis.grid(True, alpha=0.25)
    axis.legend()
    _finish_figure(figure, output_path)


def plot_sensor_measurements(
    truth: GroundTruth,
    measurements: SensorMeasurements,
    output_path: str,
) -> None:
    figure, axes = plt.subplots(2, 1, figsize=(8.5, 6.4), sharex=True)
    axes[0].plot(
        truth.time_s,
        truth.velocity_mps,
        color=COLORS["truth"],
        linewidth=2.0,
        label="True velocity",
    )
    axes[0].plot(
        measurements.time_s,
        measurements.wheel_velocity_mps,
        color=COLORS["wheel"],
        linewidth=0.9,
        alpha=0.75,
        label="Wheel measurement",
    )
    axes[0].set_ylabel("velocity (m/s)")
    axes[0].set_title("Synthetic Sensor Measurements")
    axes[0].grid(True, alpha=0.25)
    axes[0].legend()

    axes[1].plot(
        truth.time_s,
        truth.yaw_rate_rps,
        color=COLORS["truth"],
        linewidth=2.0,
        label="True yaw rate",
    )
    axes[1].plot(
        measurements.time_s,
        measurements.wheel_yaw_rate_rps,
        color=COLORS["wheel"],
        linewidth=0.8,
        alpha=0.65,
        label="Wheel yaw rate",
    )
    axes[1].plot(
        measurements.time_s,
        measurements.imu_yaw_rate_rps,
        color=COLORS["imu"],
        linewidth=0.9,
        alpha=0.75,
        label="IMU gyro",
    )
    axes[1].set_xlabel("time (s)")
    axes[1].set_ylabel("yaw rate (rad/s)")
    axes[1].grid(True, alpha=0.25)
    axes[1].legend()
    _finish_figure(figure, output_path)


def _shade_mask(
    axis: plt.Axes,
    time_s: np.ndarray,
    mask: np.ndarray,
    color: str,
    label: str,
) -> None:
    """Shade contiguous true intervals without repeating legend labels."""

    padded = np.concatenate(([False], np.asarray(mask, dtype=bool), [False]))
    transitions = np.diff(padded.astype(int))
    starts = np.flatnonzero(transitions == 1)
    ends = np.flatnonzero(transitions == -1) - 1
    for interval_index, (start, end) in enumerate(zip(starts, ends)):
        axis.axvspan(
            time_s[start],
            time_s[end],
            color=color,
            alpha=0.10,
            label=label if interval_index == 0 else None,
        )


def plot_update2_trajectories(
    truth: GroundTruth,
    estimates: dict[str, PoseEstimate],
    metrics: dict[str, MetricSummary],
    output_path: str,
) -> None:
    figure, axis = plt.subplots(figsize=(9.0, 6.2))
    axis.plot(
        truth.x_m,
        truth.y_m,
        color=COLORS["truth"],
        linewidth=2.8,
        label="Ground truth",
    )
    for key, estimate in estimates.items():
        axis.plot(
            estimate.x_m,
            estimate.y_m,
            color=ESTIMATOR_COLORS[key],
            linewidth=2.0 if key == "adaptive_vo_ekf" else 1.4,
            label=estimate.label,
        )
    axis.scatter(truth.x_m[0], truth.y_m[0], color="#111827", s=50, zorder=5)
    axis.scatter(
        truth.x_m[-1], truth.y_m[-1], color="#111827", marker="X", s=75, zorder=5
    )
    axis.set_title("Update 2 Estimator Comparison")
    axis.set_xlabel("x position (m)")
    axis.set_ylabel("y position (m)")
    axis.set_aspect("equal", adjustable="datalim")
    axis.grid(True, alpha=0.25)
    axis.legend(loc="best", fontsize=8)
    annotation = "ATE RMSE\n" + "\n".join(
        f"{estimates[key].label}: {metrics[key].ate_rmse_m:.3f} m"
        for key in estimates
    )
    axis.text(
        0.02,
        0.02,
        annotation,
        transform=axis.transAxes,
        fontsize=8,
        verticalalignment="bottom",
        bbox={"boxstyle": "round", "facecolor": "white", "alpha": 0.9},
    )
    _finish_figure(figure, output_path)


def plot_update2_errors(
    truth: GroundTruth,
    estimates: dict[str, PoseEstimate],
    measurements: SensorMeasurements,
    output_path: str,
) -> None:
    figure, axes = plt.subplots(2, 1, figsize=(9.0, 7.0), sharex=True)
    for key, estimate in estimates.items():
        axes[0].plot(
            truth.time_s,
            position_error_series(truth, estimate),
            color=ESTIMATOR_COLORS[key],
            linewidth=1.8 if key == "adaptive_vo_ekf" else 1.1,
            label=estimate.label,
        )
        axes[1].plot(
            truth.time_s,
            np.degrees(yaw_error_series(truth, estimate)),
            color=ESTIMATOR_COLORS[key],
            linewidth=1.8 if key == "adaptive_vo_ekf" else 1.1,
            label=estimate.label,
        )
    for axis in axes:
        _shade_mask(axis, truth.time_s, measurements.wheel_degraded, "#dc2626", "Wheel slip")
        _shade_mask(axis, truth.time_s, measurements.visual_degraded, "#2563eb", "Visual degradation")
        _shade_mask(axis, truth.time_s, measurements.imu_degraded, "#7c3aed", "IMU degradation")
        axis.grid(True, alpha=0.25)
    axes[0].set_title("Estimator Error and Imposed Degradation Intervals")
    axes[0].set_ylabel("position error (m)")
    axes[0].set_ylim(bottom=0.0)
    axes[0].legend(fontsize=7, ncol=2)
    axes[1].axhline(0.0, color="#64748b", linewidth=0.8)
    axes[1].set_xlabel("time (s)")
    axes[1].set_ylabel("yaw error (degrees)")
    _finish_figure(figure, output_path)


def plot_update2_measurements(
    truth: GroundTruth,
    measurements: SensorMeasurements,
    output_path: str,
) -> None:
    figure, axes = plt.subplots(3, 1, figsize=(9.0, 8.0), sharex=True)
    axes[0].plot(truth.time_s, truth.velocity_mps, color=COLORS["truth"], label="Truth")
    axes[0].plot(measurements.time_s, measurements.wheel_velocity_mps, color=COLORS["wheel"], alpha=0.75, label="Wheel")
    axes[0].plot(measurements.time_s[measurements.vo_available], measurements.vo_velocity_mps[measurements.vo_available], color=COLORS["fixed_vo"], alpha=0.65, label="VO")
    axes[0].set_ylabel("velocity (m/s)")
    axes[0].legend(ncol=3)

    axes[1].plot(truth.time_s, truth.yaw_rate_rps, color=COLORS["truth"], label="Truth")
    axes[1].plot(measurements.time_s, measurements.wheel_yaw_rate_rps, color=COLORS["wheel"], alpha=0.55, label="Wheel")
    axes[1].plot(measurements.time_s, measurements.imu_yaw_rate_rps, color=COLORS["imu"], alpha=0.65, label="IMU")
    axes[1].plot(measurements.time_s[measurements.vo_available], measurements.vo_yaw_rate_rps[measurements.vo_available], color=COLORS["fixed_vo"], alpha=0.65, label="VO")
    axes[1].set_ylabel("yaw rate (rad/s)")
    axes[1].legend(ncol=4)

    axes[2].plot(measurements.time_s, measurements.vo_quality, color=COLORS["fixed_vo"], label="VO quality")
    axes[2].scatter(measurements.time_s[~measurements.vo_available], np.zeros(np.count_nonzero(~measurements.vo_available)), color="#111827", s=8, label="VO dropout")
    axes[2].set_ylabel("quality")
    axes[2].set_xlabel("time (s)")
    axes[2].set_ylim(-0.05, 1.05)
    axes[2].legend()
    for axis in axes:
        _shade_mask(axis, truth.time_s, measurements.wheel_degraded, "#dc2626", "Wheel slip")
        _shade_mask(axis, truth.time_s, measurements.visual_degraded, "#2563eb", "Visual degradation")
        _shade_mask(axis, truth.time_s, measurements.imu_degraded, "#7c3aed", "IMU degradation")
        axis.grid(True, alpha=0.25)
    axes[0].set_title("Measurements, Quality, and Dropout")
    _finish_figure(figure, output_path)


def plot_adaptive_diagnostics(
    estimate: PoseEstimate,
    measurements: SensorMeasurements,
    output_path: str,
) -> None:
    if estimate.wheel_degradation_score is None or estimate.visual_degradation_score is None:
        raise ValueError("adaptive diagnostics require an adaptive estimate")
    figure, axes = plt.subplots(2, 1, figsize=(9.0, 6.6), sharex=True)
    axes[0].plot(estimate.time_s, estimate.wheel_degradation_score, color=COLORS["wheel"], label="Wheel score")
    axes[0].plot(estimate.time_s, estimate.visual_degradation_score, color=COLORS["fixed_vo"], label="Visual score")
    axes[0].set_ylabel("degradation score")
    axes[0].set_title("Adaptive Confidence Diagnostics")
    axes[0].legend()
    axes[1].plot(estimate.time_s, estimate.wheel_covariance_scale, color=COLORS["wheel"], label="Wheel covariance scale")
    axes[1].plot(estimate.time_s, estimate.visual_covariance_scale, color=COLORS["fixed_vo"], label="VO covariance scale")
    axes[1].set_xlabel("time (s)")
    axes[1].set_ylabel("covariance multiplier")
    axes[1].legend()
    for axis in axes:
        _shade_mask(axis, estimate.time_s, measurements.wheel_degraded, "#dc2626", "Wheel slip")
        _shade_mask(axis, estimate.time_s, measurements.visual_degraded, "#2563eb", "Visual degradation")
        axis.grid(True, alpha=0.25)
    _finish_figure(figure, output_path)
