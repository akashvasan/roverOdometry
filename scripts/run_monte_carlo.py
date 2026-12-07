#!/usr/bin/env python3
"""Run paired Monte Carlo trials for the Update 2 estimators."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_ROOT / ".cache" / "matplotlib"))
# Tiny EKF matrices benefit from one BLAS thread per worker.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from rover_odometry.config import ExperimentConfig
from rover_odometry.monte_carlo import run_monte_carlo
from rover_odometry.motion_generalization import run_motion_generalization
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
        description="Run paired Monte Carlo rover-localization experiments."
    )
    parser.add_argument("--trials", type=int, default=100)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--trajectory-families", nargs="+", choices=("all", *TRAJECTORY_FAMILIES))
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument(
        "--scenarios",
        nargs="+",
        choices=SCENARIOS,
        default=list(SCENARIOS),
    )
    parser.add_argument("--severities", nargs="+", type=float, default=[1.0])
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = ExperimentConfig(seed=args.seed)
    args.output = args.output or PROJECT_ROOT / "results" / (
        "motion_generalization" if args.trajectory_families else "monte_carlo")
    options = {}
    runner = run_monte_carlo
    if args.trajectory_families:
        if "all" in args.trajectory_families and args.trajectory_families != ["all"]:
            raise ValueError("use 'all' alone")
        runner = run_motion_generalization
        options = dict(trajectory_families=TRAJECTORY_FAMILIES if args.trajectory_families == ["all"]
                       else tuple(args.trajectory_families), workers=args.workers)
    summary = runner(
        base_config=config,
        trial_count=args.trials,
        scenario_names=tuple(args.scenarios),
        severities=tuple(args.severities),
        output_dir=args.output,
        **options,
    )
    print(f"Monte Carlo complete: {args.output.resolve()}")
    print(f"Trials per condition: {args.trials}")
    for condition, result in summary["conditions"].items():
        improvement = result["adaptive_ate_improvement_percent"]["mean"]
        print(f"{condition}: adaptive vs fixed ATE {improvement:+.1f}%")


if __name__ == "__main__":
    main()
