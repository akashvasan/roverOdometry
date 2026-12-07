"""Synthetic wheel, IMU, and visual-odometry measurement generation."""

from __future__ import annotations

import numpy as np

from .config import ScenarioConfig, SensorConfig
from .models import GroundTruth, SensorMeasurements


def simulate_sensors(
    truth: GroundTruth,
    config: SensorConfig,
    rng: np.random.Generator,
    scenario: ScenarioConfig | None = None,
) -> SensorMeasurements:
    """Create synchronized measurements and record imposed degradation masks."""

    scenario = scenario or ScenarioConfig()
    sample_count = len(truth.time_s)
    duration_s = max(float(truth.time_s[-1]), np.finfo(float).eps)

    def interval_mask(start_fraction: float, end_fraction: float) -> np.ndarray:
        return (truth.time_s >= start_fraction * duration_s) & (
            truth.time_s <= end_fraction * duration_s
        )

    wheel_degraded = interval_mask(
        scenario.wheel_start_fraction, scenario.wheel_end_fraction
    ) & (
        (scenario.wheel_velocity_slip_fraction != 0.0)
        | (scenario.wheel_yaw_rate_slip_fraction != 0.0)
    )
    visual_degraded = interval_mask(
        scenario.visual_start_fraction, scenario.visual_end_fraction
    ) & (
        (scenario.vo_noise_multiplier > 1.0)
        | (scenario.vo_dropout_probability > 0.0)
        | (scenario.vo_velocity_bias_mps != 0.0)
        | (scenario.vo_yaw_rate_bias_rps != 0.0)
    )
    imu_degraded = interval_mask(
        scenario.imu_start_fraction, scenario.imu_end_fraction
    ) & (
        (scenario.imu_noise_multiplier > 1.0)
        | (scenario.imu_bias_drift_rps != 0.0)
    )

    wheel_profile = np.zeros(sample_count, dtype=float)
    if np.any(wheel_degraded):
        phase = np.linspace(0.0, np.pi, int(np.count_nonzero(wheel_degraded)))
        wheel_profile[wheel_degraded] = 0.70 + 0.30 * np.sin(phase) ** 2

    imu_bias_rps = float(
        rng.normal(config.imu_bias_mean_rps, config.imu_bias_std_rps)
    )
    wheel_velocity_mps = (
        truth.velocity_mps
        * (
            1.0
            + config.wheel_velocity_scale_error
            + scenario.wheel_velocity_slip_fraction * wheel_profile
        )
        + rng.normal(0.0, config.wheel_velocity_std_mps, sample_count)
    )
    wheel_yaw_rate_rps = (
        truth.yaw_rate_rps
        * (
            1.0
            + config.wheel_yaw_rate_scale_error
            + scenario.wheel_yaw_rate_slip_fraction * wheel_profile
        )
        + rng.normal(0.0, config.wheel_yaw_rate_std_rps, sample_count)
    )

    imu_noise_std = np.full(sample_count, config.imu_yaw_rate_std_rps)
    imu_noise_std[imu_degraded] *= scenario.imu_noise_multiplier
    imu_bias_drift = np.zeros(sample_count, dtype=float)
    if np.any(imu_degraded):
        phase = np.linspace(0.0, 1.0, int(np.count_nonzero(imu_degraded)))
        imu_bias_drift[imu_degraded] = scenario.imu_bias_drift_rps * phase
    imu_yaw_rate_rps = (
        truth.yaw_rate_rps
        + imu_bias_rps
        + imu_bias_drift
        + rng.normal(0.0, imu_noise_std, sample_count)
    )

    vo_velocity_std = np.full(sample_count, config.vo_velocity_std_mps)
    vo_yaw_std = np.full(sample_count, config.vo_yaw_rate_std_rps)
    vo_velocity_std[visual_degraded] *= scenario.vo_noise_multiplier
    vo_yaw_std[visual_degraded] *= scenario.vo_noise_multiplier
    vo_velocity_mps = truth.velocity_mps + rng.normal(
        0.0, vo_velocity_std, sample_count
    )
    vo_yaw_rate_rps = truth.yaw_rate_rps + rng.normal(
        0.0, vo_yaw_std, sample_count
    )
    vo_velocity_mps[visual_degraded] += scenario.vo_velocity_bias_mps
    vo_yaw_rate_rps[visual_degraded] += scenario.vo_yaw_rate_bias_rps

    vo_quality = np.full(sample_count, 0.95, dtype=float)
    if np.any(visual_degraded):
        degraded_quality = 0.42 / max(scenario.severity, 0.5)
        vo_quality[visual_degraded] = np.clip(
            degraded_quality
            + rng.normal(0.0, 0.06, int(np.count_nonzero(visual_degraded))),
            0.05,
            0.70,
        )
    vo_available = np.ones(sample_count, dtype=bool)
    if scenario.vo_dropout_probability > 0.0 and np.any(visual_degraded):
        dropout_draws = rng.random(int(np.count_nonzero(visual_degraded)))
        vo_available[visual_degraded] = (
            dropout_draws >= scenario.vo_dropout_probability
        )
        vo_quality[~vo_available] = 0.0
        # Missing values remain finite for portable CSV/JSON output. The mask is
        # authoritative and the estimator never consumes these placeholders.
        vo_velocity_mps[~vo_available] = 0.0
        vo_yaw_rate_rps[~vo_available] = 0.0

    return SensorMeasurements(
        time_s=truth.time_s.copy(),
        wheel_velocity_mps=wheel_velocity_mps,
        wheel_yaw_rate_rps=wheel_yaw_rate_rps,
        imu_yaw_rate_rps=imu_yaw_rate_rps,
        vo_velocity_mps=vo_velocity_mps,
        vo_yaw_rate_rps=vo_yaw_rate_rps,
        vo_quality=vo_quality,
        vo_available=vo_available,
        wheel_degraded=wheel_degraded.astype(bool),
        visual_degraded=visual_degraded.astype(bool),
        imu_degraded=imu_degraded.astype(bool),
        imu_bias_rps=imu_bias_rps,
    )
