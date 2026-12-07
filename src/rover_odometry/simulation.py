"""Deterministic synthetic planar-rover ground truth."""

from __future__ import annotations

import numpy as np

from .config import SimulationConfig
from .models import GroundTruth

TRAJECTORY_FAMILIES = (
    "straight", "gentle_weave", "s_turn", "tight_turns", "stop_go",
    "variable_speed", "sustained_left", "alternating_turns", "figure_eight",
    "mixed_reference",
)


def _motion_profile(
    time_s: np.ndarray, duration_s: float, family: str, parameters: dict[str, float]
) -> tuple[np.ndarray, np.ndarray]:
    """Bounded forward motion and smooth steering, with normalized timing."""
    u = time_s / duration_s
    phase = parameters["phase_rad"]
    shift = parameters["timing_shift_fraction"]
    q = u + shift
    speed = 0.46 + 0.035 * np.sin(4 * np.pi * u + phase)

    def pulse(start: float, end: float) -> np.ndarray:
        return 0.5 * (np.tanh((q - start) / 0.025) - np.tanh((q - end) / 0.025))

    if family == "straight":
        rate = 0.002 * np.sin(2 * np.pi * u + phase)
    elif family == "gentle_weave":
        rate = 0.055 * np.sin(4 * np.pi * u + phase)
    elif family == "s_turn":
        rate = 0.13 * (pulse(0.18, 0.40) - pulse(0.55, 0.77))
    elif family == "tight_turns":
        rate = 0.30 * np.sin(6 * np.pi * u + phase)
        speed *= 0.8
    elif family == "stop_go":
        speed = 0.52 * (0.5 + 0.5 * np.cos(8 * np.pi * u + phase)) ** 2
        rate = 0.16 * np.sin(4 * np.pi * u) * speed / 0.52
    elif family == "variable_speed":
        speed = 0.44 + 0.24 * np.sin(4 * np.pi * u + phase)
        rate = 0.075 * np.sin(4 * np.pi * u)
    elif family == "sustained_left":
        rate = 0.12 * pulse(0.12, 0.88)
    elif family == "alternating_turns":
        rate = 0.17 * (pulse(0.10, 0.25) - pulse(0.30, 0.45)
                       + pulse(0.50, 0.65) - pulse(0.70, 0.85))
    elif family == "figure_eight":
        # Two smooth opposing lobes; nominal half-lobe heading change is 2*pi.
        rate = (2 * np.pi**2 / duration_s) * np.sin(2 * np.pi * u)
        speed *= 0.85
    else:
        # The original profile, including its deliberate steering intervals.
        speed = (0.46 + 0.055 * np.sin(2 * np.pi * time_s / 18 + phase)
                 + 0.025 * np.sin(2 * np.pi * time_s / 7.5 + phase))
        rate = 0.055 * np.sin(2 * np.pi * time_s / 22)
        rate += np.where((time_s >= 12) & (time_s < 20), 0.105, 0.0)
        rate += np.where((time_s >= 32) & (time_s < 41), -0.13, 0.0)
        rate += np.where((time_s >= 49) & (time_s < 55), 0.085, 0.0)
    return speed * parameters["speed_scale"], np.clip(
        rate * parameters["turn_rate_scale"], -0.45, 0.45
    )


def wrap_angle(angle: np.ndarray | float) -> np.ndarray | float:
    """Wrap radians to the half-open interval [-pi, pi)."""

    return (angle + np.pi) % (2.0 * np.pi) - np.pi


def generate_ground_truth(
    config: SimulationConfig,
    trajectory_family: str = "mixed_reference",
    trajectory_seed: int | None = None,
) -> GroundTruth:
    """Generate a reproducible family; omitted arguments preserve the original path."""

    if trajectory_family not in TRAJECTORY_FAMILIES:
        raise ValueError(f"unknown trajectory family: {trajectory_family}")
    if not np.isfinite(config.duration_s) or not np.isfinite(config.dt_s):
        raise ValueError("duration and dt must be finite")

    sample_count = int(round(config.duration_s / config.dt_s)) + 1
    time_s = np.arange(sample_count, dtype=float) * config.dt_s
    if sample_count < 2:
        raise ValueError("trajectory must contain at least two time samples")

    velocity_mps = (
        0.46
        + 0.055 * np.sin(2.0 * np.pi * time_s / 18.0)
        + 0.025 * np.sin(2.0 * np.pi * time_s / 7.5)
    )
    yaw_rate_rps = 0.055 * np.sin(2.0 * np.pi * time_s / 22.0)
    yaw_rate_rps += np.where((time_s >= 12.0) & (time_s < 20.0), 0.105, 0.0)
    yaw_rate_rps += np.where((time_s >= 32.0) & (time_s < 41.0), -0.13, 0.0)
    yaw_rate_rps += np.where((time_s >= 49.0) & (time_s < 55.0), 0.085, 0.0)

    parameters = dict(speed_scale=1.0, turn_rate_scale=1.0,
                      phase_rad=0.0, timing_shift_fraction=0.0)
    if trajectory_seed is not None:
        rng = np.random.default_rng(trajectory_seed)
        parameters = dict(speed_scale=float(rng.uniform(0.85, 1.15)),
                          turn_rate_scale=float(rng.uniform(0.85, 1.15)),
                          phase_rad=float(rng.uniform(-0.3, 0.3)),
                          timing_shift_fraction=float(rng.uniform(-0.025, 0.025)))
    if trajectory_family != "mixed_reference" or trajectory_seed is not None:
        velocity_mps, yaw_rate_rps = _motion_profile(
            time_s, config.duration_s, trajectory_family, parameters
        )

    x_m = np.empty(sample_count, dtype=float)
    y_m = np.empty(sample_count, dtype=float)
    yaw_rad = np.empty(sample_count, dtype=float)
    x_m[0] = config.initial_x_m
    y_m[0] = config.initial_y_m
    yaw_rad[0] = config.initial_yaw_rad

    for index in range(1, sample_count):
        dt_s = time_s[index] - time_s[index - 1]
        yaw_mid = yaw_rad[index - 1] + 0.5 * yaw_rate_rps[index - 1] * dt_s
        x_m[index] = (
            x_m[index - 1]
            + velocity_mps[index - 1] * np.cos(yaw_mid) * dt_s
        )
        y_m[index] = (
            y_m[index - 1]
            + velocity_mps[index - 1] * np.sin(yaw_mid) * dt_s
        )
        yaw_rad[index] = wrap_angle(
            yaw_rad[index - 1] + yaw_rate_rps[index - 1] * dt_s
        )

    return GroundTruth(
        time_s=time_s,
        x_m=x_m,
        y_m=y_m,
        yaw_rad=yaw_rad,
        velocity_mps=velocity_mps,
        yaw_rate_rps=yaw_rate_rps,
        metadata={
            "trajectory_family": trajectory_family,
            "trajectory_seed": trajectory_seed,
            "trajectory_parameters": parameters,
            "duration_s": float(time_s[-1]),
            "requested_duration_s": config.duration_s,
            "dt_s": config.dt_s,
            "path_length_m": float(np.sum(np.hypot(np.diff(x_m), np.diff(y_m)))),
            "initial_pose": [config.initial_x_m, config.initial_y_m, config.initial_yaw_rad],
        },
    )
