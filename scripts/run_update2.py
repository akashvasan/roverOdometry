#!/usr/bin/env python3
"""Run one complete Project Update 2 estimator comparison."""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_ROOT / ".cache" / "matplotlib"))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from rover_odometry.config import (
    ExperimentConfig,
    SimulationConfig,
    scenario_config,
)
from rover_odometry.experiment import run_update2_experiment
from rover_odometry.simulation import TRAJECTORY_FAMILIES


SCENARIOS = (
    "nominal",
    "wheel_slip",
    "visual_degradation",
    "imu_degradation",
    "combined",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare wheel-only, fixed fusion, and adaptive fusion."
    )
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--trajectory-family", choices=TRAJECTORY_FAMILIES, default="mixed_reference")
    parser.add_argument("--trajectory-seed", type=int, default=None)
    parser.add_argument("--duration", type=float, default=60.0)
    parser.add_argument("--dt", type=float, default=0.05)
    parser.add_argument("--scenario", choices=SCENARIOS, default="combined")
    parser.add_argument("--severity", type=float, default=1.0)
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "results" / "update2",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = replace(
        ExperimentConfig(),
        seed=args.seed,
        trajectory_family=args.trajectory_family,
        trajectory_seed=args.trajectory_seed,
        simulation=SimulationConfig(duration_s=args.duration, dt_s=args.dt),
        scenario=scenario_config(args.scenario, args.severity),
        output_dir=args.output,
    )
    result = run_update2_experiment(config)

    print(f"Experiment complete: {result.output_dir.resolve()}")
    print(f"Scenario: {config.scenario.name} (severity {config.scenario.severity:g})")
    print(f"VO availability: {result.measurements.vo_available.mean():.1%}")
    print()
    print("Estimator                    ATE RMSE   Final error   Yaw RMSE")
    print("---------------------------  ---------  ------------  --------")
    for name in (
        "wheel_only",
        "wheel_imu_ekf",
        "fixed_vo_ekf",
        "adaptive_vo_ekf",
    ):
        estimate = result.estimates[name]
        metrics = result.metrics[name]
        print(
            f"{estimate.label:<27}  {metrics.ate_rmse_m:>7.3f} m"
            f"  {metrics.final_position_error_m:>10.3f} m"
            f"  {metrics.yaw_rmse_deg:>7.3f} deg"
        )


if __name__ == "__main__":
    main()
