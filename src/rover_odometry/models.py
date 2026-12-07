"""Shared typed containers for simulation and estimator data."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]


def _validate_series(series: dict[str, FloatArray]) -> None:
    lengths: set[int] = set()
    for name, values in series.items():
        array = np.asarray(values)
        if array.ndim != 1:
            raise ValueError(f"{name} must be a one-dimensional array")
        lengths.add(len(array))
        if not np.all(np.isfinite(array)):
            raise ValueError(f"{name} contains a non-finite value")
    if len(lengths) != 1:
        raise ValueError("all time series must have the same length")


@dataclass(frozen=True)
class GroundTruth:
    time_s: FloatArray
    x_m: FloatArray
    y_m: FloatArray
    yaw_rad: FloatArray
    velocity_mps: FloatArray
    yaw_rate_rps: FloatArray
    metadata: dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _validate_series(
            {
                "time_s": self.time_s,
                "x_m": self.x_m,
                "y_m": self.y_m,
                "yaw_rad": self.yaw_rad,
                "velocity_mps": self.velocity_mps,
                "yaw_rate_rps": self.yaw_rate_rps,
            }
        )


@dataclass(frozen=True)
class SensorMeasurements:
    time_s: FloatArray
    wheel_velocity_mps: FloatArray
    wheel_yaw_rate_rps: FloatArray
    imu_yaw_rate_rps: FloatArray
    vo_velocity_mps: FloatArray
    vo_yaw_rate_rps: FloatArray
    vo_quality: FloatArray
    vo_available: NDArray[np.bool_]
    wheel_degraded: NDArray[np.bool_]
    visual_degraded: NDArray[np.bool_]
    imu_degraded: NDArray[np.bool_]
    imu_bias_rps: float

    def __post_init__(self) -> None:
        _validate_series(
            {
                "time_s": self.time_s,
                "wheel_velocity_mps": self.wheel_velocity_mps,
                "wheel_yaw_rate_rps": self.wheel_yaw_rate_rps,
                "imu_yaw_rate_rps": self.imu_yaw_rate_rps,
                "vo_velocity_mps": self.vo_velocity_mps,
                "vo_yaw_rate_rps": self.vo_yaw_rate_rps,
                "vo_quality": self.vo_quality,
            }
        )
        expected = len(self.time_s)
        for name in (
            "vo_available",
            "wheel_degraded",
            "visual_degraded",
            "imu_degraded",
        ):
            values = np.asarray(getattr(self, name))
            if values.shape != (expected,) or values.dtype.kind != "b":
                raise ValueError(f"{name} must be a boolean array of length {expected}")
        if np.any((self.vo_quality < 0.0) | (self.vo_quality > 1.0)):
            raise ValueError("vo_quality must be in [0, 1]")
        if not np.isfinite(self.imu_bias_rps):
            raise ValueError("imu_bias_rps must be finite")


@dataclass(frozen=True)
class PoseEstimate:
    label: str
    time_s: FloatArray
    x_m: FloatArray
    y_m: FloatArray
    yaw_rad: FloatArray
    covariance: FloatArray | None = None
    wheel_degradation_score: FloatArray | None = None
    visual_degradation_score: FloatArray | None = None
    wheel_covariance_scale: FloatArray | None = None
    visual_covariance_scale: FloatArray | None = None

    def __post_init__(self) -> None:
        _validate_series(
            {
                "time_s": self.time_s,
                "x_m": self.x_m,
                "y_m": self.y_m,
                "yaw_rad": self.yaw_rad,
            }
        )
        if self.covariance is not None:
            covariance = np.asarray(self.covariance)
            expected = (len(self.time_s), 6, 6)
            if covariance.shape != expected:
                raise ValueError(
                    f"covariance must have shape {expected}, got {covariance.shape}"
                )
            if not np.all(np.isfinite(covariance)):
                raise ValueError("covariance contains a non-finite value")
        for name in (
            "wheel_degradation_score",
            "visual_degradation_score",
            "wheel_covariance_scale",
            "visual_covariance_scale",
        ):
            values = getattr(self, name)
            if values is not None:
                array = np.asarray(values)
                if array.shape != (len(self.time_s),):
                    raise ValueError(f"{name} must match the time-series length")
                if not np.all(np.isfinite(array)):
                    raise ValueError(f"{name} contains a non-finite value")
