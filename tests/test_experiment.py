import json
from dataclasses import replace

from rover_odometry.config import ExperimentConfig, SimulationConfig
from rover_odometry.experiment import run_experiment


def test_experiment_writes_all_expected_outputs(tmp_path) -> None:
    config = replace(
        ExperimentConfig(seed=5),
        simulation=SimulationConfig(duration_s=2.0, dt_s=0.1),
        output_dir=tmp_path,
    )
    result = run_experiment(config)

    expected = {
        "metrics.json",
        "trajectories.csv",
        "trajectory_comparison.png",
        "position_error.png",
        "yaw_error.png",
        "sensor_measurements.png",
    }
    assert expected == {path.name for path in tmp_path.iterdir()}
    payload = json.loads((tmp_path / "metrics.json").read_text())
    assert payload["seed"] == 5
    assert set(payload["estimators"]) == {"wheel_only", "wheel_imu_ekf"}
    assert result.output_dir == tmp_path
