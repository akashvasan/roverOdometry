import numpy as np

from rover_odometry.config import SensorConfig, SimulationConfig, scenario_config
from rover_odometry.estimators import wheel_only_dead_reckoning
from rover_odometry.sensors import simulate_sensors
from rover_odometry.simulation import generate_ground_truth, wrap_angle


def test_ground_truth_has_expected_length_and_finite_values() -> None:
    config = SimulationConfig(duration_s=10.0, dt_s=0.1)
    truth = generate_ground_truth(config)

    assert len(truth.time_s) == 101
    assert np.all(np.isfinite(truth.x_m))
    assert np.all(np.isfinite(truth.y_m))
    assert np.all(truth.yaw_rad >= -np.pi)
    assert np.all(truth.yaw_rad < np.pi)


def test_zero_noise_wheel_odometry_matches_ground_truth() -> None:
    truth = generate_ground_truth(SimulationConfig(duration_s=20.0, dt_s=0.05))
    measurements = simulate_sensors(
        truth,
        SensorConfig(
            wheel_velocity_std_mps=0.0,
            wheel_velocity_scale_error=0.0,
            wheel_yaw_rate_std_rps=0.0,
            wheel_yaw_rate_scale_error=0.0,
            imu_yaw_rate_std_rps=0.0,
            imu_bias_mean_rps=0.0,
            imu_bias_std_rps=0.0,
        ),
        np.random.default_rng(3),
    )
    estimate = wheel_only_dead_reckoning(measurements, (0.0, 0.0, 0.0))

    assert np.allclose(estimate.x_m, truth.x_m, atol=1e-12)
    assert np.allclose(estimate.y_m, truth.y_m, atol=1e-12)
    assert np.allclose(estimate.yaw_rad, truth.yaw_rad, atol=1e-12)


def test_sensor_generation_is_reproducible() -> None:
    truth = generate_ground_truth(SimulationConfig(duration_s=2.0, dt_s=0.1))
    config = SensorConfig()
    first = simulate_sensors(truth, config, np.random.default_rng(11))
    second = simulate_sensors(truth, config, np.random.default_rng(11))

    assert np.array_equal(first.wheel_velocity_mps, second.wheel_velocity_mps)
    assert np.array_equal(first.wheel_yaw_rate_rps, second.wheel_yaw_rate_rps)
    assert np.array_equal(first.imu_yaw_rate_rps, second.imu_yaw_rate_rps)
    assert np.array_equal(first.vo_velocity_mps, second.vo_velocity_mps)
    assert np.array_equal(first.vo_yaw_rate_rps, second.vo_yaw_rate_rps)
    assert np.array_equal(first.vo_available, second.vo_available)
    assert first.imu_bias_rps == second.imu_bias_rps


def test_combined_scenario_records_degradation_and_dropout() -> None:
    truth = generate_ground_truth(SimulationConfig(duration_s=10.0, dt_s=0.1))
    measurements = simulate_sensors(
        truth,
        SensorConfig(),
        np.random.default_rng(5),
        scenario_config("combined"),
    )

    assert np.any(measurements.wheel_degraded)
    assert np.any(measurements.visual_degraded)
    assert np.any(measurements.imu_degraded)
    assert np.any(~measurements.vo_available)
    assert np.all(measurements.vo_quality[~measurements.vo_available] == 0.0)


def test_wrap_angle_interval() -> None:
    wrapped = wrap_angle(np.array([-3.0 * np.pi, -np.pi, np.pi, 3.0 * np.pi]))
    assert np.all(wrapped >= -np.pi)
    assert np.all(wrapped < np.pi)
