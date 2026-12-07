#!/usr/bin/env python3
"""Export the first nominal trajectory from each final-study motion family."""

import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache" / "matplotlib"))
sys.path.insert(0, str(ROOT / "src"))

from rover_odometry.config import SimulationConfig
from rover_odometry.simulation import TRAJECTORY_FAMILIES, generate_ground_truth


def main() -> None:
    study = ROOT / "results" / "motion_generalization"
    manifest = json.loads((study / "run_manifest.json").read_text())
    config = SimulationConfig(**manifest["base_config"]["simulation"])
    with (study / "trial_metrics.csv").open() as handle:
        rows = {r["trajectory_family"]: r for r in csv.DictReader(handle)
                if r["scenario"] == "nominal" and r["trial"] == "0"
                and r["estimator"] == "wheel_only"}
    trajectories = []
    for family in TRAJECTORY_FAMILIES:
        seed = int(rows[family]["trajectory_seed"])
        truth = generate_ground_truth(config, family, seed)
        assert truth.metadata["path_length_m"] == float(rows[family]["path_length_m"])
        trajectories.append({"family": family, "trajectory_seed": str(seed),
                             "metadata": truth.metadata,
                             "x_m": truth.x_m.tolist(), "y_m": truth.y_m.tolist()})
    target = ROOT / "results" / "trajectory_gallery"
    target.mkdir(exist_ok=True)
    (target / "trajectories.json").write_text(json.dumps({
        "source": "motion_generalization nominal trial 0, base seed 20261207",
        "trajectories": trajectories}, indent=2) + "\n")
    print(target / "trajectories.json")


if __name__ == "__main__":
    main()
