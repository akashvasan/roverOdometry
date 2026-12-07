"""Compact aggregate and representative motion-generalization figures."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .monte_carlo import COLORS, ESTIMATOR_LABELS, ESTIMATOR_ORDER


def plot_motion_summary(summary: dict, output_dir: Path) -> None:
    for grouping, filename, title in (
        ("conditions", "ate_summary.png", "ATE by sensor condition"),
        ("trajectory_families", "ate_by_family.png", "ATE by motion family"),
    ):
        groups = summary[grouping]
        fig, ax = plt.subplots(figsize=(13, 6))
        x = np.arange(len(groups))
        for i, estimator in enumerate(ESTIMATOR_ORDER):
            stats = [g["estimators"][estimator] for g in groups.values()]
            ax.bar(x + (i - 1.5) * 0.19,
                   [s["ate_rmse_m"]["mean"] for s in stats], 0.19,
                   yerr=[1.96 * s["ate_rmse_m"]["std"] / np.sqrt(s["trial_count"]) for s in stats],
                   capsize=2, color=COLORS[estimator], label=ESTIMATOR_LABELS[estimator])
        ax.set_xticks(x, [k.replace("_", " ") for k in groups], rotation=25, ha="right")
        ax.set(ylabel="Mean ATE (m); bars: ±1.96 SE", title=title)
        ax.legend(ncol=4)
        ax.grid(axis="y", alpha=0.2)
        fig.tight_layout()
        fig.savefig(output_dir / filename, dpi=160)
        plt.close(fig)

    families = list(summary["trajectory_families"])
    conditions = list(summary["conditions"])
    cells = summary["condition_trajectory_family"]
    values = np.array([[cells[f][c]["paired"]["relative_improvement_percent"]["mean"]
                        for c in conditions] for f in families])
    fig, ax = plt.subplots(figsize=(max(9, len(conditions) * 1.7), 8))
    limit = max(1, float(np.max(np.abs(values))))
    im = ax.imshow(values, cmap="RdBu", vmin=-limit, vmax=limit, aspect="auto")
    for i, family in enumerate(families):
        for j, condition in enumerate(conditions):
            ci = cells[family][condition]["paired"]["relative_mean_improvement_ci95_percent"]
            star = "*" if ci[0] > 0 or ci[1] < 0 else ""
            ax.text(j, i, f"{values[i,j]:+.1f}%{star}", ha="center", va="center",
                    color="white" if abs(values[i,j]) > limit * 0.65 else "black")
    ax.set_xticks(range(len(conditions)), [c.replace("_", " ") for c in conditions], rotation=25, ha="right")
    ax.set_yticks(range(len(families)), [f.replace("_", " ") for f in families])
    ax.set_title("Mean paired adaptive ATE improvement (%)\n* Paired bootstrap 95% CI excludes zero; unadjusted")
    fig.colorbar(im, ax=ax, label="Positive = adaptive improves")
    fig.tight_layout()
    fig.savefig(output_dir / "generalization_heatmap.png", dpi=170)
    plt.close(fig)

    fig, axes = plt.subplots(len(conditions), 1, figsize=(13, 3.0 * len(conditions)), squeeze=False)
    for ax, condition in zip(axes[:, 0], conditions):
        for i, estimator in enumerate(("fixed_vo_ekf", "adaptive_vo_ekf")):
            stats = [cells[f][condition]["estimators"][estimator] for f in families]
            ax.errorbar(np.arange(len(families)) + (i - 0.5) * 0.16,
                        [s["ate_rmse_m"]["mean"] for s in stats],
                        yerr=[1.96 * s["ate_rmse_m"]["std"] / np.sqrt(s["trial_count"]) for s in stats],
                        fmt="o", capsize=3, color=COLORS[estimator], label=ESTIMATOR_LABELS[estimator])
        ax.set_title(condition.replace("_", " "))
        ax.set_ylabel("Mean ATE (m)")
        ax.set_xticks(range(len(families)), [f.replace("_", " ") for f in families], rotation=20, ha="right")
        ax.grid(alpha=0.2)
        ax.legend()
    fig.suptitle("Fixed versus adaptive by family and condition (±1.96 SE)")
    fig.tight_layout()
    fig.savefig(output_dir / "ate_by_family_condition.png", dpi=150)
    plt.close(fig)


def plot_representative(truth, measurements, estimates, output_path: Path) -> None:
    """Show path, errors, imposed events and covariance scales in one figure."""
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    path, error, wheel, visual = axes.flat
    path.plot(truth.x_m, truth.y_m, color="black", label="Truth")
    for name in ("fixed_vo_ekf", "adaptive_vo_ekf"):
        e = estimates[name]
        path.plot(e.x_m, e.y_m, color=COLORS[name], label=ESTIMATOR_LABELS[name])
        error.plot(truth.time_s, np.hypot(e.x_m-truth.x_m, e.y_m-truth.y_m),
                   color=COLORS[name], label=ESTIMATOR_LABELS[name])
    path.set(xlabel="x (m)", ylabel="y (m)")
    path.set_aspect("equal", adjustable="datalim")
    path.legend()
    error.set(ylabel="Position error (m)")
    adaptive = estimates["adaptive_vo_ekf"]
    wheel.plot(truth.time_s, adaptive.wheel_covariance_scale, color="#059669")
    wheel.set(ylabel="Wheel covariance multiplier")
    visual.plot(truth.time_s, adaptive.visual_covariance_scale, color="#7c3aed")
    visual.set(ylabel="VO covariance multiplier")
    for ax in (error, wheel, visual):
        for field, color, label in (("wheel_degraded", "#059669", "Wheel event"),
                                    ("visual_degraded", "#7c3aed", "VO event"),
                                    ("imu_degraded", "#dc2626", "IMU event")):
            mask = getattr(measurements, field)
            if np.any(mask):
                ax.axvspan(truth.time_s[mask][0], truth.time_s[mask][-1], color=color, alpha=0.1, label=label)
        ax.set_xlabel("Time (s)")
        ax.grid(alpha=0.2)
    error.legend(fontsize=8)
    fig.suptitle(f"{truth.metadata['trajectory_family']} — {output_path.stem}\nFirst trial selected in advance")
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
