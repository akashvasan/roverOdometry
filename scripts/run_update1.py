#!/usr/bin/env python3
"""Run the synthetic baseline prepared for the October 7 update."""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_ROOT / ".cache" / "matplotlib"))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from rover_odometry.config import ExperimentConfig, SimulationConfig
from rover_odometry.experiment import run_experiment


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run synthetic wheel-only and wheel+IMU rover localization."
    )
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--duration", type=float, default=60.0)
    parser.add_argument("--dt", type=float, default=0.05)
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "results" / "update1",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    base_config = ExperimentConfig()
    config = replace(
        base_config,
        seed=args.seed,
        simulation=SimulationConfig(duration_s=args.duration, dt_s=args.dt),
        output_dir=args.output,
    )
    result = run_experiment(config)

    print(f"Experiment complete: {result.output_dir.resolve()}")
    print(f"Simulated IMU bias: {result.measurements.imu_bias_rps:.5f} rad/s")
    print()
    print("Estimator          ATE RMSE   Final error   Yaw RMSE")
    print("-----------------  ---------  ------------  --------")
    for name, label in (
        ("wheel_only", "Wheel only"),
        ("wheel_imu_ekf", "Wheel + IMU EKF"),
    ):
        metrics = result.metrics[name]
        print(
            f"{label:<17}  {metrics.ate_rmse_m:>7.3f} m"
            f"  {metrics.final_position_error_m:>10.3f} m"
            f"  {metrics.yaw_rmse_deg:>7.3f} deg"
        )


if __name__ == "__main__":
    main()

