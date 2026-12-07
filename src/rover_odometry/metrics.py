"""Trajectory error metrics for planar localization."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from .models import GroundTruth, PoseEstimate
from .simulation import wrap_angle


@dataclass(frozen=True)
class MetricSummary:
    ate_rmse_m: float
    mean_position_error_m: float
    final_position_error_m: float
    relative_final_drift_percent: float
    yaw_rmse_deg: float
    final_yaw_error_deg: float
    peak_degradation_position_error_m: float | None = None
    recovery_time_s: float | None = None

    def to_dict(self) -> dict[str, float]:
        return asdict(self)


def position_error_series(truth: GroundTruth, estimate: PoseEstimate) -> np.ndarray:
    return np.hypot(estimate.x_m - truth.x_m, estimate.y_m - truth.y_m)


def yaw_error_series(truth: GroundTruth, estimate: PoseEstimate) -> np.ndarray:
    return np.asarray(wrap_angle(estimate.yaw_rad - truth.yaw_rad))


def calculate_metrics(
    truth: GroundTruth,
    estimate: PoseEstimate,
    degradation_mask: np.ndarray | None = None,
) -> MetricSummary:
    """Calculate absolute and endpoint planar localization metrics."""

    if len(truth.time_s) != len(estimate.time_s):
        raise ValueError("truth and estimate lengths do not match")

    position_error_m = position_error_series(truth, estimate)
    yaw_error_rad = yaw_error_series(truth, estimate)
    path_length_m = float(
        np.sum(np.hypot(np.diff(truth.x_m), np.diff(truth.y_m)))
    )
    final_position_error_m = float(position_error_m[-1])
    relative_drift = (
        100.0 * final_position_error_m / path_length_m if path_length_m > 0 else 0.0
    )

    peak_degradation_error: float | None = None
    recovery_time_s: float | None = None
    if degradation_mask is not None:
        mask = np.asarray(degradation_mask, dtype=bool)
        if mask.shape != position_error_m.shape:
            raise ValueError("degradation_mask must match the trajectory length")
        if np.any(mask):
            peak_degradation_error = float(np.max(position_error_m[mask]))
            first = int(np.flatnonzero(mask)[0])
            last = int(np.flatnonzero(mask)[-1])
            pre_error = position_error_m[:first]
            baseline = float(np.median(pre_error)) if len(pre_error) else 0.0
            recovery_threshold = max(0.15, 1.20 * baseline + 0.05)
            recovered = np.flatnonzero(
                position_error_m[last + 1 :] <= recovery_threshold
            )
            if len(recovered):
                recovery_index = last + 1 + int(recovered[0])
                recovery_time_s = float(
                    truth.time_s[recovery_index] - truth.time_s[last]
                )

    return MetricSummary(
        ate_rmse_m=float(np.sqrt(np.mean(np.square(position_error_m)))),
        mean_position_error_m=float(np.mean(position_error_m)),
        final_position_error_m=final_position_error_m,
        relative_final_drift_percent=relative_drift,
        yaw_rmse_deg=float(np.degrees(np.sqrt(np.mean(np.square(yaw_error_rad))))),
        final_yaw_error_deg=float(np.degrees(abs(yaw_error_rad[-1]))),
        peak_degradation_position_error_m=peak_degradation_error,
        recovery_time_s=recovery_time_s,
    )
