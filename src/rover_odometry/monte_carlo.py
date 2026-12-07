"""Paired Monte Carlo evaluation for the Update 2 estimator comparison."""

from __future__ import annotations

import csv
import json
from dataclasses import fields, replace
from pathlib import Path
from typing import Iterable

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from .config import ExperimentConfig, scenario_config
from .experiment import evaluate_update2_estimators
from .metrics import MetricSummary

ESTIMATOR_ORDER = (
    "wheel_only",
    "wheel_imu_ekf",
    "fixed_vo_ekf",
    "adaptive_vo_ekf",
)
ESTIMATOR_LABELS = {
    "wheel_only": "Wheel only",
    "wheel_imu_ekf": "Wheel + IMU",
    "fixed_vo_ekf": "Fixed VO",
    "adaptive_vo_ekf": "Adaptive VO",
}
COLORS = {
    "wheel_only": "#dc2626",
    "wheel_imu_ekf": "#059669",
    "fixed_vo_ekf": "#2563eb",
    "adaptive_vo_ekf": "#d97706",
}


def _numeric_metric_names() -> tuple[str, ...]:
    return tuple(field.name for field in fields(MetricSummary))


def _summarize(values: Iterable[float | None]) -> dict[str, float | None]:
    array = np.asarray([value for value in values if value is not None], dtype=float)
    if len(array) == 0:
        return {"mean": None, "median": None, "std": None, "p95": None}
    return {
        "mean": float(np.mean(array)),
        "median": float(np.median(array)),
        "std": float(np.std(array, ddof=1)) if len(array) > 1 else 0.0,
        "p95": float(np.percentile(array, 95)),
    }


def _is_failure(metrics: MetricSummary) -> bool:
    return (
        not np.isfinite(metrics.ate_rmse_m)
        or metrics.ate_rmse_m > 5.0
        or metrics.relative_final_drift_percent > 20.0
    )


def _write_summary_plot(summary: dict, output_path: Path) -> None:
    condition_keys = list(summary["conditions"])
    x = np.arange(len(condition_keys), dtype=float)
    width = 0.19
    figure, axis = plt.subplots(figsize=(10.0, 5.5))
    for estimator_index, estimator in enumerate(ESTIMATOR_ORDER):
        means = [
            summary["conditions"][condition]["estimators"][estimator][
                "ate_rmse_m"
            ]["mean"]
            for condition in condition_keys
        ]
        axis.bar(
            x + (estimator_index - 1.5) * width,
            means,
            width,
            color=COLORS[estimator],
            label=ESTIMATOR_LABELS[estimator],
        )
    axis.set_xticks(x)
    axis.set_xticklabels(
        [condition.replace("_", " ") for condition in condition_keys],
        rotation=18,
        ha="right",
    )
    axis.set_ylabel("mean ATE RMSE (m)")
    axis.set_title("Paired Monte Carlo Estimator Comparison")
    axis.grid(True, axis="y", alpha=0.25)
    axis.legend(ncol=2)
    figure.tight_layout()
    figure.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(figure)


def run_monte_carlo(
    base_config: ExperimentConfig,
    trial_count: int,
    scenario_names: tuple[str, ...],
    severities: tuple[float, ...],
    output_dir: Path,
) -> dict:
    """Run paired trials and write raw and aggregate reproducibility artifacts."""

    if trial_count <= 0:
        raise ValueError("trial_count must be positive")
    if not scenario_names:
        raise ValueError("at least one scenario is required")
    if not severities:
        raise ValueError("at least one severity is required")
    output_dir.mkdir(parents=True, exist_ok=True)

    records: list[dict[str, object]] = []
    condition_index = 0
    for scenario_name in scenario_names:
        for severity in severities:
            condition_index += 1
            condition = (
                scenario_name
                if len(severities) == 1
                else f"{scenario_name}_s{severity:g}"
            )
            for trial in range(trial_count):
                seed = base_config.seed + condition_index * 100_000 + trial
                config = replace(
                    base_config,
                    seed=seed,
                    scenario=scenario_config(scenario_name, severity),
                )
                _, _, _, metrics = evaluate_update2_estimators(config)
                for estimator, metric in metrics.items():
                    records.append(
                        {
                            "condition": condition,
                            "scenario": scenario_name,
                            "severity": severity,
                            "trial": trial,
                            "seed": seed,
                            "estimator": estimator,
                            **metric.to_dict(),
                            "failure": _is_failure(metric),
                        }
                    )

    csv_fields = list(records[0])
    with (output_dir / "trial_metrics.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=csv_fields)
        writer.writeheader()
        writer.writerows(records)

    summary: dict[str, object] = {
        "trial_count_per_condition": trial_count,
        "base_seed": base_config.seed,
        "conditions": {},
    }
    condition_names = list(dict.fromkeys(str(row["condition"]) for row in records))
    for condition in condition_names:
        condition_rows = [row for row in records if row["condition"] == condition]
        estimators: dict[str, object] = {}
        for estimator in ESTIMATOR_ORDER:
            rows = [row for row in condition_rows if row["estimator"] == estimator]
            estimator_summary = {
                metric_name: _summarize(row[metric_name] for row in rows)
                for metric_name in _numeric_metric_names()
            }
            estimator_summary["failure_rate"] = float(
                np.mean([bool(row["failure"]) for row in rows])
            )
            estimators[estimator] = estimator_summary

        fixed_rows = {
            int(row["trial"]): row
            for row in condition_rows
            if row["estimator"] == "fixed_vo_ekf"
        }
        adaptive_rows = {
            int(row["trial"]): row
            for row in condition_rows
            if row["estimator"] == "adaptive_vo_ekf"
        }
        paired_improvements = []
        for trial, fixed in fixed_rows.items():
            adaptive = adaptive_rows[trial]
            fixed_ate = float(fixed["ate_rmse_m"])
            adaptive_ate = float(adaptive["ate_rmse_m"])
            paired_improvements.append(
                100.0 * (fixed_ate - adaptive_ate) / max(fixed_ate, 1e-12)
            )
        summary["conditions"][condition] = {
            "scenario": condition_rows[0]["scenario"],
            "severity": condition_rows[0]["severity"],
            "estimators": estimators,
            "adaptive_ate_improvement_percent": _summarize(paired_improvements),
        }

    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    _write_summary_plot(summary, output_dir / "ate_summary.png")
    return summary
