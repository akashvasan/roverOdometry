import numpy as np

from rover_odometry.config import ExperimentConfig
from rover_odometry.estimators import wheel_imu_ekf, wheel_only_dead_reckoning
from rover_odometry.metrics import calculate_metrics
from rover_odometry.sensors import simulate_sensors
from rover_odometry.simulation import generate_ground_truth


def test_ekf_covariance_is_finite_symmetric_and_positive_semidefinite() -> None:
    config = ExperimentConfig(seed=7)
    truth = generate_ground_truth(config.simulation)
    measurements = simulate_sensors(
        truth, config.sensors, np.random.default_rng(config.seed)
    )
    estimate = wheel_imu_ekf(
        measurements,
        (truth.x_m[0], truth.y_m[0], truth.yaw_rad[0]),
        config.filter,
        config.sensors,
    )

    assert estimate.covariance is not None
    assert np.all(np.isfinite(estimate.covariance))
    assert np.allclose(
        estimate.covariance,
        np.swapaxes(estimate.covariance, 1, 2),
        atol=1e-12,
    )
    minimum_eigenvalue = min(
        np.linalg.eigvalsh(matrix).min() for matrix in estimate.covariance
    )
    assert minimum_eigenvalue >= -1e-10


def test_default_ekf_improves_over_wheel_only() -> None:
    config = ExperimentConfig(seed=7)
    truth = generate_ground_truth(config.simulation)
    measurements = simulate_sensors(
        truth, config.sensors, np.random.default_rng(config.seed)
    )
    initial_pose = (truth.x_m[0], truth.y_m[0], truth.yaw_rad[0])
    wheel = wheel_only_dead_reckoning(measurements, initial_pose)
    fused = wheel_imu_ekf(
        measurements, initial_pose, config.filter, config.sensors
    )

    wheel_metrics = calculate_metrics(truth, wheel)
    fused_metrics = calculate_metrics(truth, fused)
    assert fused_metrics.ate_rmse_m < wheel_metrics.ate_rmse_m
    assert fused_metrics.yaw_rmse_deg < wheel_metrics.yaw_rmse_deg

