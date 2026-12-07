import numpy as np

from rover_odometry.config import SimulationConfig
from rover_odometry.metrics import calculate_metrics
from rover_odometry.models import PoseEstimate
from rover_odometry.simulation import generate_ground_truth


def test_identical_trajectory_has_zero_error() -> None:
    truth = generate_ground_truth(SimulationConfig(duration_s=5.0, dt_s=0.1))
    estimate = PoseEstimate(
        label="Perfect",
        time_s=truth.time_s.copy(),
        x_m=truth.x_m.copy(),
        y_m=truth.y_m.copy(),
        yaw_rad=truth.yaw_rad.copy(),
    )

    metrics = calculate_metrics(truth, estimate)
    assert metrics.ate_rmse_m == 0.0
    assert metrics.final_position_error_m == 0.0
    assert metrics.relative_final_drift_percent == 0.0
    assert metrics.yaw_rmse_deg == 0.0

