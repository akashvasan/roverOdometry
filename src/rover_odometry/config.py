"""Configuration values for the synthetic rover experiments."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class SimulationConfig:
    """Ground-truth trajectory settings."""

    duration_s: float = 60.0
    dt_s: float = 0.05
    initial_x_m: float = 0.0
    initial_y_m: float = 0.0
    initial_yaw_rad: float = 0.0

    def __post_init__(self) -> None:
        if self.duration_s <= 0:
            raise ValueError("duration_s must be positive")
        if self.dt_s <= 0:
            raise ValueError("dt_s must be positive")


@dataclass(frozen=True)
class SensorConfig:
    """Noise parameters used to synthesize rover sensors."""

    wheel_velocity_std_mps: float = 0.018
    wheel_velocity_scale_error: float = 0.008
    wheel_yaw_rate_std_rps: float = 0.060
    wheel_yaw_rate_scale_error: float = 0.040
    imu_yaw_rate_std_rps: float = 0.008
    imu_bias_mean_rps: float = 0.012
    imu_bias_std_rps: float = 0.003
    vo_velocity_std_mps: float = 0.028
    vo_yaw_rate_std_rps: float = 0.018

    def __post_init__(self) -> None:
        nonnegative = {
            "wheel_velocity_std_mps": self.wheel_velocity_std_mps,
            "wheel_yaw_rate_std_rps": self.wheel_yaw_rate_std_rps,
            "imu_yaw_rate_std_rps": self.imu_yaw_rate_std_rps,
            "imu_bias_std_rps": self.imu_bias_std_rps,
            "vo_velocity_std_mps": self.vo_velocity_std_mps,
            "vo_yaw_rate_std_rps": self.vo_yaw_rate_std_rps,
        }
        for name, value in nonnegative.items():
            if value < 0:
                raise ValueError(f"{name} must be nonnegative")


@dataclass(frozen=True)
class FilterConfig:
    """Planar EKF covariance parameters."""

    initial_position_std_m: float = 0.01
    initial_yaw_std_rad: float = 0.01
    initial_velocity_std_mps: float = 0.10
    initial_yaw_rate_std_rps: float = 0.10
    initial_gyro_bias_std_rps: float = 0.006
    gyro_bias_calibration_duration_s: float = 2.0
    process_position_std_m: float = 0.002
    process_yaw_std_rad: float = 0.002
    process_velocity_std_mps: float = 0.08
    process_yaw_rate_std_rps: float = 0.08
    process_gyro_bias_std_rps: float = 0.00005


@dataclass(frozen=True)
class ScenarioConfig:
    """A recorded sensor-degradation schedule for one synthetic run.

    Interval bounds are fractions of the trajectory duration so the same
    scenario also works in short tests and longer experiments.
    """

    name: str = "nominal"
    severity: float = 1.0
    wheel_start_fraction: float = 0.25
    wheel_end_fraction: float = 0.45
    wheel_velocity_slip_fraction: float = 0.0
    wheel_yaw_rate_slip_fraction: float = 0.0
    visual_start_fraction: float = 0.42
    visual_end_fraction: float = 0.72
    vo_noise_multiplier: float = 1.0
    vo_dropout_probability: float = 0.0
    vo_velocity_bias_mps: float = 0.0
    vo_yaw_rate_bias_rps: float = 0.0
    imu_start_fraction: float = 0.55
    imu_end_fraction: float = 0.85
    imu_noise_multiplier: float = 1.0
    imu_bias_drift_rps: float = 0.0

    def __post_init__(self) -> None:
        if self.severity < 0:
            raise ValueError("severity must be nonnegative")
        for prefix in ("wheel", "visual", "imu"):
            start = getattr(self, f"{prefix}_start_fraction")
            end = getattr(self, f"{prefix}_end_fraction")
            if not 0.0 <= start <= end <= 1.0:
                raise ValueError(f"invalid {prefix} interval fractions")
        if self.vo_noise_multiplier < 1.0 or self.imu_noise_multiplier < 1.0:
            raise ValueError("noise multipliers must be at least one")
        if not 0.0 <= self.vo_dropout_probability <= 1.0:
            raise ValueError("vo_dropout_probability must be in [0, 1]")


def scenario_config(name: str, severity: float = 1.0) -> ScenarioConfig:
    """Build one of the experimental conditions defined in the Methods draft."""

    if severity < 0:
        raise ValueError("severity must be nonnegative")
    key = name.lower().replace("-", "_")
    if key == "nominal":
        return ScenarioConfig(name=key, severity=severity)
    wheel = key in {"wheel_slip", "combined"}
    visual = key in {"visual_degradation", "combined"}
    imu = key in {"imu_degradation", "combined"}
    if not any((wheel, visual, imu)):
        raise ValueError(f"unknown scenario: {name}")
    return ScenarioConfig(
        name=key,
        severity=severity,
        wheel_velocity_slip_fraction=0.32 * severity if wheel else 0.0,
        wheel_yaw_rate_slip_fraction=0.22 * severity if wheel else 0.0,
        vo_noise_multiplier=1.0 + 5.0 * severity if visual else 1.0,
        vo_dropout_probability=min(0.45 * severity, 0.85) if visual else 0.0,
        vo_velocity_bias_mps=0.055 * severity if visual else 0.0,
        vo_yaw_rate_bias_rps=-0.030 * severity if visual else 0.0,
        imu_noise_multiplier=1.0 + 4.0 * severity if imu else 1.0,
        imu_bias_drift_rps=0.018 * severity if imu else 0.0,
    )


@dataclass(frozen=True)
class AdaptiveConfig:
    """Tuning constants for bounded covariance adaptation."""

    residual_threshold_sigma: float = 2.0
    visual_quality_threshold: float = 0.75
    smoothing_time_constant_s: float = 0.6
    wheel_alpha: float = 2.5
    visual_alpha: float = 3.0
    maximum_covariance_scale: float = 80.0

    def __post_init__(self) -> None:
        if self.residual_threshold_sigma < 0:
            raise ValueError("residual threshold must be nonnegative")
        if not 0.0 < self.visual_quality_threshold <= 1.0:
            raise ValueError("visual_quality_threshold must be in (0, 1]")
        if self.smoothing_time_constant_s <= 0:
            raise ValueError("smoothing time constant must be positive")
        if self.wheel_alpha < 0 or self.visual_alpha < 0:
            raise ValueError("adaptive gains must be nonnegative")
        if self.maximum_covariance_scale < 1.0:
            raise ValueError("maximum covariance scale must be at least one")


@dataclass(frozen=True)
class ExperimentConfig:
    """Complete configuration for one reproducible experiment."""

    seed: int = 7
    simulation: SimulationConfig = field(default_factory=SimulationConfig)
    sensors: SensorConfig = field(default_factory=SensorConfig)
    filter: FilterConfig = field(default_factory=FilterConfig)
    scenario: ScenarioConfig = field(default_factory=ScenarioConfig)
    adaptive: AdaptiveConfig = field(default_factory=AdaptiveConfig)
    output_dir: Path = Path("results/update1")
    trajectory_family: str = "mixed_reference"
    trajectory_seed: int | None = None
