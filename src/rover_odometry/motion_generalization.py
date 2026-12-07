"""Reproducible motion-family evaluation with bounded process parallelism."""

from __future__ import annotations

import csv
import hashlib
import json
import multiprocessing
import platform
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from .config import ExperimentConfig, scenario_config
from .experiment import evaluate_update2_estimators
from .monte_carlo import _is_failure
from .motion_plotting import plot_motion_summary, plot_representative
from .motion_statistics import summarize_records, trial_seeds
from .simulation import TRAJECTORY_FAMILIES


def _evaluate_job(job: tuple) -> list[dict]:
    base, family, scenario, severity, trial, condition, example_path = job
    trajectory_seed, sensor_seed = trial_seeds(base.seed, family, scenario, severity, trial)
    config = replace(base, seed=sensor_seed, trajectory_family=family,
                     trajectory_seed=trajectory_seed, scenario=scenario_config(scenario, severity))
    # Numerical exceptions intentionally abort the run, rather than silently
    # dropping trials or treating missing metrics as successful observations.
    truth, measurements, estimates, metrics = evaluate_update2_estimators(config)
    if example_path is not None:
        plot_representative(truth, measurements, estimates, example_path)
    metadata = truth.metadata
    return [{
        "condition": condition, "scenario": scenario, "severity": severity,
        "base_seed": base.seed, "trajectory_family": family,
        "trajectory_seed": trajectory_seed, "sensor_seed": sensor_seed,
        "trial": trial, "trial_id": f"{family}/{scenario}/{float(severity).hex()}/{trial}",
        "estimator": estimator,
        "trajectory_parameters": json.dumps(metadata["trajectory_parameters"], sort_keys=True),
        "duration_s": metadata["duration_s"], "dt_s": metadata["dt_s"],
        "path_length_m": metadata["path_length_m"],
        "initial_pose": json.dumps(metadata["initial_pose"]),
        **metric.to_dict(), "failure": _is_failure(metric), "numerical_failure": False,
    } for estimator, metric in metrics.items()]


def run_motion_generalization(
    base_config: ExperimentConfig,
    trial_count: int,
    scenario_names: tuple[str, ...],
    severities: tuple[float, ...],
    output_dir: Path,
    trajectory_families: tuple[str, ...] = TRAJECTORY_FAMILIES,
    workers: int = 1,
) -> dict:
    """Run every requested cell; refuse to overwrite existing study artifacts."""
    if trial_count <= 0 or workers <= 0:
        raise ValueError("trials and workers must be positive")
    for name, values in (("families", trajectory_families), ("scenarios", scenario_names),
                         ("severities", severities)):
        if not values or len(set(values)) != len(values):
            raise ValueError(f"{name} must be nonempty and unique")
    if not set(trajectory_families) <= set(TRAJECTORY_FAMILIES):
        raise ValueError("unknown trajectory family")
    for scenario in scenario_names:
        for severity in severities:
            if not np.isfinite(severity):
                raise ValueError("severity must be finite")
            if scenario_config(scenario, severity).name != scenario:
                raise ValueError("use canonical scenario names")
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"output directory is not empty: {output_dir}; choose a new directory")
    output_dir.mkdir(parents=True, exist_ok=True)
    examples = output_dir / "representatives"
    examples.mkdir()
    configuration = asdict(base_config)
    configuration["output_dir"] = str(base_config.output_dir)
    manifest = {
        "status": "running", "base_config": configuration,
        "trajectory_families": list(trajectory_families),
        "scenarios": list(scenario_names), "severities": list(severities),
        "trials_per_family_condition": trial_count, "workers": workers,
        "seed_scheme": "motion-v1: first 8 SHA-256 bytes, big endian; JSON compact array [version, stream, base_seed, family, scenario, float(severity).hex(), trial]",
        "bootstrap": "2000 paired resamples within each family-condition cell; percentile CI for mean; unadjusted for multiple comparisons",
        "failure_definition": "ATE > 5 m or final relative drift > 20%; numerical errors abort the run",
        "adaptive_parameters_frozen": True,
        "python_version": platform.python_version(), "numpy_version": np.__version__,
        "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in sorted(Path(__file__).parent.glob("*.py"))},
        "representative_selection": "trial 0 for first, middle and last requested families; first and last requested scenarios; first severity",
    }
    manifest_path = output_dir / "run_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    example_families = {trajectory_families[0], trajectory_families[len(trajectory_families)//2], trajectory_families[-1]}
    jobs = []
    for family in trajectory_families:
        for scenario in scenario_names:
            for severity in severities:
                condition = scenario if len(severities) == 1 else f"{scenario}_s{severity!r}"
                for trial in range(trial_count):
                    example = (examples / f"{family}_{condition}.png"
                               if trial == 0 and family in example_families
                               and scenario in {scenario_names[0], scenario_names[-1]}
                               and severity == severities[0] else None)
                    jobs.append((base_config, family, scenario, severity, trial, condition, example))
    start = time.monotonic()
    records = []
    pool = None
    try:
        if workers == 1:
            results = map(_evaluate_job, jobs)
        else:
            pool = ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn"))
            results = pool.map(_evaluate_job, jobs, chunksize=1)
        with (output_dir / "trial_metrics.csv").open("w", newline="") as handle:
            writer = None
            for completed, rows in enumerate(results, 1):
                if writer is None:
                    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                    writer.writeheader()
                writer.writerows(rows)
                records.extend(rows)
                if completed % 25 == 0 or completed == len(jobs):
                    handle.flush()
                    print(f"Completed {completed}/{len(jobs)} paired trials ({time.monotonic()-start:.1f}s)", flush=True)
    except Exception as error:
        manifest.update(status="failed", error=repr(error), completed_paired_trials=len(records)//4)
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        raise
    finally:
        if pool is not None:
            pool.shutdown(wait=True, cancel_futures=True)
    summary = {
        "base_seed": base_config.seed,
        "trial_count_per_family_condition": trial_count,
        "total_paired_trials": len(jobs), "total_estimator_runs": len(records),
        "numerical_failures": 0, "bootstrap_repetitions": 2000,
        **summarize_records(records),
    }
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    plot_motion_summary(summary, output_dir)
    manifest.update(status="complete", completed_paired_trials=len(jobs),
                    elapsed_seconds=time.monotonic()-start)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    return summary
