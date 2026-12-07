"""Dead reckoning and fixed/adaptive planar sensor-fusion EKFs."""

from __future__ import annotations

import numpy as np

from .config import AdaptiveConfig, FilterConfig, SensorConfig
from .models import PoseEstimate, SensorMeasurements
from .simulation import wrap_angle


def wheel_only_dead_reckoning(
    measurements: SensorMeasurements,
    initial_pose: tuple[float, float, float],
) -> PoseEstimate:
    """Integrate wheel-derived forward velocity and yaw rate."""

    sample_count = len(measurements.time_s)
    x_m = np.empty(sample_count, dtype=float)
    y_m = np.empty(sample_count, dtype=float)
    yaw_rad = np.empty(sample_count, dtype=float)
    x_m[0], y_m[0], yaw_rad[0] = initial_pose

    for index in range(1, sample_count):
        dt_s = measurements.time_s[index] - measurements.time_s[index - 1]
        velocity = measurements.wheel_velocity_mps[index - 1]
        yaw_rate = measurements.wheel_yaw_rate_rps[index - 1]
        yaw_mid = yaw_rad[index - 1] + 0.5 * yaw_rate * dt_s
        x_m[index] = x_m[index - 1] + velocity * np.cos(yaw_mid) * dt_s
        y_m[index] = y_m[index - 1] + velocity * np.sin(yaw_mid) * dt_s
        yaw_rad[index] = wrap_angle(yaw_rad[index - 1] + yaw_rate * dt_s)

    return PoseEstimate(
        label="Wheel only",
        time_s=measurements.time_s.copy(),
        x_m=x_m,
        y_m=y_m,
        yaw_rad=yaw_rad,
    )


class PlanarWheelImuEKF:
    """EKF for [x, y, yaw, velocity, yaw_rate, gyro_bias]."""

    STATE_SIZE = 6

    def __init__(
        self,
        filter_config: FilterConfig,
        sensor_config: SensorConfig,
        initial_pose: tuple[float, float, float],
        initial_velocity_mps: float,
        initial_yaw_rate_rps: float,
        initial_gyro_bias_rps: float,
    ) -> None:
        self.config = filter_config
        self.sensor_config = sensor_config
        self.state = np.array(
            [
                initial_pose[0],
                initial_pose[1],
                initial_pose[2],
                initial_velocity_mps,
                initial_yaw_rate_rps,
                initial_gyro_bias_rps,
            ],
            dtype=float,
        )
        self.covariance = np.diag(
            np.square(
                [
                    filter_config.initial_position_std_m,
                    filter_config.initial_position_std_m,
                    filter_config.initial_yaw_std_rad,
                    filter_config.initial_velocity_std_mps,
                    filter_config.initial_yaw_rate_std_rps,
                    filter_config.initial_gyro_bias_std_rps,
                ]
            )
        )

    def predict(self, dt_s: float) -> None:
        """Propagate the constant-velocity, constant-yaw-rate model."""

        x_m, y_m, yaw_rad, velocity_mps, yaw_rate_rps, gyro_bias_rps = self.state
        yaw_mid = yaw_rad + 0.5 * yaw_rate_rps * dt_s

        predicted = np.array(
            [
                x_m + velocity_mps * np.cos(yaw_mid) * dt_s,
                y_m + velocity_mps * np.sin(yaw_mid) * dt_s,
                wrap_angle(yaw_rad + yaw_rate_rps * dt_s),
                velocity_mps,
                yaw_rate_rps,
                gyro_bias_rps,
            ]
        )

        jacobian = np.eye(self.STATE_SIZE)
        jacobian[0, 2] = -velocity_mps * np.sin(yaw_mid) * dt_s
        jacobian[0, 3] = np.cos(yaw_mid) * dt_s
        jacobian[0, 4] = -0.5 * velocity_mps * np.sin(yaw_mid) * dt_s**2
        jacobian[1, 2] = velocity_mps * np.cos(yaw_mid) * dt_s
        jacobian[1, 3] = np.sin(yaw_mid) * dt_s
        jacobian[1, 4] = 0.5 * velocity_mps * np.cos(yaw_mid) * dt_s**2
        jacobian[2, 4] = dt_s

        standard_deviations = np.array(
            [
                self.config.process_position_std_m,
                self.config.process_position_std_m,
                self.config.process_yaw_std_rad,
                self.config.process_velocity_std_mps,
                self.config.process_yaw_rate_std_rps,
                self.config.process_gyro_bias_std_rps,
            ]
        )
        process_noise = np.diag(np.square(standard_deviations)) * dt_s

        self.state = predicted
        self.covariance = (
            jacobian @ self.covariance @ jacobian.T + process_noise
        )

    def _linear_update(
        self,
        measurement: np.ndarray,
        observation: np.ndarray,
        measurement_noise: np.ndarray,
    ) -> None:
        """Apply one linear measurement update using Joseph covariance form."""

        innovation = measurement - observation @ self.state
        innovation_covariance = (
            observation @ self.covariance @ observation.T + measurement_noise
        )
        kalman_gain = np.linalg.solve(
            innovation_covariance,
            observation @ self.covariance,
        ).T

        self.state = self.state + kalman_gain @ innovation
        self.state[2] = wrap_angle(self.state[2])

        identity = np.eye(self.STATE_SIZE)
        residual_transform = identity - kalman_gain @ observation
        self.covariance = (
            residual_transform @ self.covariance @ residual_transform.T
            + kalman_gain @ measurement_noise @ kalman_gain.T
        )
        self.covariance = 0.5 * (self.covariance + self.covariance.T)

    def update(
        self,
        wheel_velocity_mps: float,
        wheel_yaw_rate_rps: float,
        imu_yaw_rate_rps: float,
        vo_velocity_mps: float | None = None,
        vo_yaw_rate_rps: float | None = None,
        wheel_covariance_scale: float = 1.0,
        vo_covariance_scale: float = 1.0,
    ) -> None:
        """Fuse available motion measurements with per-sensor covariance scales."""

        values = [wheel_velocity_mps, wheel_yaw_rate_rps, imu_yaw_rate_rps]
        observation = np.zeros((3, self.STATE_SIZE), dtype=float)
        observation[0, 3] = 1.0
        observation[1, 4] = 1.0
        observation[2, 4] = 1.0
        observation[2, 5] = 1.0
        variances = [
            max(self.sensor_config.wheel_velocity_std_mps, 1e-9) ** 2
            * wheel_covariance_scale,
            max(self.sensor_config.wheel_yaw_rate_std_rps, 1e-9) ** 2
            * wheel_covariance_scale,
            max(self.sensor_config.imu_yaw_rate_std_rps, 1e-9) ** 2,
        ]
        if vo_velocity_mps is not None and vo_yaw_rate_rps is not None:
            vo_observation = np.zeros((2, self.STATE_SIZE), dtype=float)
            vo_observation[0, 3] = 1.0
            vo_observation[1, 4] = 1.0
            observation = np.vstack((observation, vo_observation))
            values.extend((vo_velocity_mps, vo_yaw_rate_rps))
            variances.extend(
                (
                    max(self.sensor_config.vo_velocity_std_mps, 1e-9) ** 2
                    * vo_covariance_scale,
                    max(self.sensor_config.vo_yaw_rate_std_rps, 1e-9) ** 2
                    * vo_covariance_scale,
                )
            )
        self._linear_update(
            np.asarray(values, dtype=float),
            observation,
            np.diag(np.asarray(variances, dtype=float)),
        )


def _initial_gyro_bias(
    measurements: SensorMeasurements, filter_config: FilterConfig
) -> float:
    calibration_end = min(
        len(measurements.time_s),
        max(
            1,
            int(
                np.searchsorted(
                    measurements.time_s,
                    filter_config.gyro_bias_calibration_duration_s,
                    side="right",
                )
            ),
        ),
    )
    return float(
        np.median(
            measurements.imu_yaw_rate_rps[:calibration_end]
            - measurements.wheel_yaw_rate_rps[:calibration_end]
        )
    )


def wheel_imu_ekf(
    measurements: SensorMeasurements,
    initial_pose: tuple[float, float, float],
    filter_config: FilterConfig,
    sensor_config: SensorConfig,
) -> PoseEstimate:
    """Run the wheel + IMU EKF over an aligned measurement sequence."""

    sample_count = len(measurements.time_s)
    initial_gyro_bias_rps = _initial_gyro_bias(measurements, filter_config)
    ekf = PlanarWheelImuEKF(
        filter_config=filter_config,
        sensor_config=sensor_config,
        initial_pose=initial_pose,
        initial_velocity_mps=measurements.wheel_velocity_mps[0],
        initial_yaw_rate_rps=measurements.wheel_yaw_rate_rps[0],
        initial_gyro_bias_rps=initial_gyro_bias_rps,
    )

    x_m = np.empty(sample_count, dtype=float)
    y_m = np.empty(sample_count, dtype=float)
    yaw_rad = np.empty(sample_count, dtype=float)
    covariance = np.empty((sample_count, 6, 6), dtype=float)

    ekf.update(
        measurements.wheel_velocity_mps[0],
        measurements.wheel_yaw_rate_rps[0],
        measurements.imu_yaw_rate_rps[0],
    )
    x_m[0], y_m[0], yaw_rad[0] = ekf.state[:3]
    covariance[0] = ekf.covariance

    for index in range(1, sample_count):
        dt_s = measurements.time_s[index] - measurements.time_s[index - 1]
        ekf.predict(dt_s)
        ekf.update(
            measurements.wheel_velocity_mps[index],
            measurements.wheel_yaw_rate_rps[index],
            measurements.imu_yaw_rate_rps[index],
        )
        x_m[index], y_m[index], yaw_rad[index] = ekf.state[:3]
        covariance[index] = ekf.covariance

    return PoseEstimate(
        label="Wheel + IMU EKF",
        time_s=measurements.time_s.copy(),
        x_m=x_m,
        y_m=y_m,
        yaw_rad=yaw_rad,
        covariance=covariance,
    )


def wheel_imu_vo_ekf(
    measurements: SensorMeasurements,
    initial_pose: tuple[float, float, float],
    filter_config: FilterConfig,
    sensor_config: SensorConfig,
    adaptive_config: AdaptiveConfig | None = None,
) -> PoseEstimate:
    """Run fixed-confidence or adaptive wheel--IMU--VO fusion.

    Passing ``adaptive_config=None`` keeps all nominal covariances fixed. With
    an adaptive configuration, wheel and VO covariance are inflated according
    to smoothed, normalized cross-sensor residuals and VO quality.
    """

    sample_count = len(measurements.time_s)
    initial_gyro_bias_rps = _initial_gyro_bias(measurements, filter_config)
    ekf = PlanarWheelImuEKF(
        filter_config=filter_config,
        sensor_config=sensor_config,
        initial_pose=initial_pose,
        initial_velocity_mps=measurements.wheel_velocity_mps[0],
        initial_yaw_rate_rps=measurements.wheel_yaw_rate_rps[0],
        initial_gyro_bias_rps=initial_gyro_bias_rps,
    )

    x_m = np.empty(sample_count, dtype=float)
    y_m = np.empty(sample_count, dtype=float)
    yaw_rad = np.empty(sample_count, dtype=float)
    covariance = np.empty((sample_count, 6, 6), dtype=float)
    wheel_scores = np.zeros(sample_count, dtype=float)
    visual_scores = np.zeros(sample_count, dtype=float)
    wheel_scales = np.ones(sample_count, dtype=float)
    visual_scales = np.ones(sample_count, dtype=float)

    wheel_score = 0.0
    visual_score = 0.0
    translation_sigma = max(
        np.hypot(
            sensor_config.wheel_velocity_std_mps,
            sensor_config.vo_velocity_std_mps,
        ),
        1e-9,
    )
    wheel_imu_rotation_sigma = max(
        np.hypot(
            sensor_config.wheel_yaw_rate_std_rps,
            sensor_config.imu_yaw_rate_std_rps,
        ),
        1e-9,
    )
    vo_imu_rotation_sigma = max(
        np.hypot(
            sensor_config.vo_yaw_rate_std_rps,
            sensor_config.imu_yaw_rate_std_rps,
        ),
        1e-9,
    )

    for index in range(sample_count):
        if index > 0:
            dt_s = measurements.time_s[index] - measurements.time_s[index - 1]
            ekf.predict(dt_s)
        else:
            dt_s = (
                measurements.time_s[1] - measurements.time_s[0]
                if sample_count > 1
                else 0.05
            )

        vo_available = bool(measurements.vo_available[index])
        wheel_scale = 1.0
        visual_scale = 1.0
        if adaptive_config is not None:
            corrected_gyro = measurements.imu_yaw_rate_rps[index] - ekf.state[5]
            rotation_residual = abs(
                measurements.wheel_yaw_rate_rps[index] - corrected_gyro
            ) / wheel_imu_rotation_sigma
            wheel_rotation_excess = max(
                0.0,
                rotation_residual - adaptive_config.residual_threshold_sigma,
            )
            quality = float(measurements.vo_quality[index])
            if vo_available:
                translation_residual = abs(
                    measurements.wheel_velocity_mps[index]
                    - measurements.vo_velocity_mps[index]
                ) / translation_sigma
                translation_excess = max(
                    0.0,
                    translation_residual
                    - adaptive_config.residual_threshold_sigma,
                )
                vo_rotation_residual = abs(
                    measurements.vo_yaw_rate_rps[index] - corrected_gyro
                ) / vo_imu_rotation_sigma
                vo_rotation_excess = max(
                    0.0,
                    vo_rotation_residual
                    - adaptive_config.residual_threshold_sigma,
                )
                wheel_raw = np.hypot(
                    quality * translation_excess,
                    wheel_rotation_excess,
                )
                quality_deficit = max(
                    0.0,
                    (
                        adaptive_config.visual_quality_threshold - quality
                    )
                    / adaptive_config.visual_quality_threshold,
                )
                visual_raw = np.hypot(
                    (1.0 - quality) * translation_excess,
                    (1.0 - quality) * vo_rotation_excess,
                ) + 3.0 * quality_deficit
            else:
                wheel_raw = wheel_rotation_excess
                visual_raw = 4.0

            smoothing = dt_s / (
                adaptive_config.smoothing_time_constant_s + dt_s
            )
            wheel_score += smoothing * (float(wheel_raw) - wheel_score)
            visual_score += smoothing * (float(visual_raw) - visual_score)
            wheel_scale = min(
                1.0 + adaptive_config.wheel_alpha * wheel_score**2,
                adaptive_config.maximum_covariance_scale,
            )
            visual_scale = min(
                1.0 + adaptive_config.visual_alpha * visual_score**2,
                adaptive_config.maximum_covariance_scale,
            )

        ekf.update(
            measurements.wheel_velocity_mps[index],
            measurements.wheel_yaw_rate_rps[index],
            measurements.imu_yaw_rate_rps[index],
            measurements.vo_velocity_mps[index] if vo_available else None,
            measurements.vo_yaw_rate_rps[index] if vo_available else None,
            wheel_covariance_scale=wheel_scale,
            vo_covariance_scale=visual_scale,
        )
        x_m[index], y_m[index], yaw_rad[index] = ekf.state[:3]
        covariance[index] = ekf.covariance
        wheel_scores[index] = wheel_score
        visual_scores[index] = visual_score
        wheel_scales[index] = wheel_scale
        visual_scales[index] = visual_scale

    adaptive = adaptive_config is not None
    return PoseEstimate(
        label=(
            "Wheel + IMU + VO adaptive EKF"
            if adaptive
            else "Wheel + IMU + VO fixed EKF"
        ),
        time_s=measurements.time_s.copy(),
        x_m=x_m,
        y_m=y_m,
        yaw_rad=yaw_rad,
        covariance=covariance,
        wheel_degradation_score=wheel_scores if adaptive else None,
        visual_degradation_score=visual_scores if adaptive else None,
        wheel_covariance_scale=wheel_scales if adaptive else None,
        visual_covariance_scale=visual_scales if adaptive else None,
    )
