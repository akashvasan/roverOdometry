# Rover Odometry

A reproducible planar-rover simulation for comparing wheel-only dead reckoning,
fixed-confidence sensor fusion, and adaptive-confidence fusion. It includes
synthetic wheel, IMU, and visual-odometry measurements; controlled sensor
degradation; paired Monte Carlo trials; quantitative metrics; and
presentation-ready figures.

## What the baseline does

1. Generates a 60-second 2-D rover trajectory with straight and turning motion.
2. Simulates noisy wheel velocity, wheel yaw-rate, and biased IMU gyro data.
3. Runs wheel-only dead reckoning.
4. Runs a wheel + IMU EKF with state
   `[x, y, yaw, velocity, yaw_rate, gyro_bias]`.
5. Reports ATE RMSE, final position error, relative drift, and yaw error.
6. Saves aligned CSV data, JSON metrics, and four PNG figures.

Ground truth is used only for estimator initialization and evaluation. It is
never supplied to either estimator during the run.

The EKF performs a two-second startup calibration by taking the median
difference between the IMU and wheel yaw-rate measurements. This estimates the
constant gyro bias without using ground truth.

## Run the October 7 experiment

The script can run directly from a checkout:

```bash
python3 scripts/run_update1.py
```

Optional arguments:

```bash
python3 scripts/run_update1.py \
  --seed 7 \
  --duration 60 \
  --dt 0.05 \
  --output results/update1
```

Generated outputs:

```text
results/update1/
├── metrics.json
├── trajectories.csv
├── position_error.png
├── sensor_measurements.png
├── trajectory_comparison.png
└── yaw_error.png
```

## Run the Project Update 2 comparison

The Update 2 experiment evaluates four estimators on the exact same trajectory
and sensor realization:

1. Wheel-only dead reckoning.
2. Fixed-confidence wheel + IMU EKF.
3. Fixed-confidence wheel + IMU + visual-odometry EKF.
4. Adaptive-confidence wheel + IMU + visual-odometry EKF.

Run the default combined-degradation case:

```bash
python3 scripts/run_update2.py
```

Select a condition and severity:

```bash
python3 scripts/run_update2.py \
  --scenario wheel_slip \
  --severity 1.0 \
  --seed 7 \
  --output results/update2-wheel-slip
```

Available conditions are `nominal`, `wheel_slip`, `visual_degradation`,
`imu_degradation`, and `combined`. Degradation intervals are stored in the run
configuration and exported with the aligned data; they are never supplied to
the estimator.

The adaptive estimator calculates normalized cross-sensor residuals, combines
them with visual quality and dropout status, smooths the resulting degradation
scores, and applies bounded covariance inflation:

```text
R_i(k) = clip(R_i,nominal * (1 + alpha_i * score_i(k)^2))
```

Generated outputs:

```text
results/update2/
├── metrics.json
├── trajectories.csv
├── trajectory_comparison.png
├── error_comparison.png
├── sensor_degradation.png
└── adaptive_diagnostics.png
```

## Run paired Monte Carlo trials

Run 100 paired trials for every condition:

```bash
python3 scripts/run_monte_carlo.py --trials 100
```

For a quick development run or a targeted severity sweep:

```bash
python3 scripts/run_monte_carlo.py \
  --trials 10 \
  --scenarios wheel_slip visual_degradation combined \
  --severities 0.5 1.0 1.5
```

Each paired trial uses one recorded seed and gives all four estimators the same
measurements. The runner saves raw trial metrics, aggregate mean/median/standard
deviation/95th-percentile statistics, failure rates, paired adaptive-versus-
fixed ATE improvement, and a summary figure.

## Development setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e ".[dev]"
python3 -m pytest
```

## Metrics and verification

Each deterministic run reports ATE RMSE, mean and final position error, relative
final drift, yaw RMSE, final yaw error, peak error during degradation, and
recovery time when the estimator returns to its pre-event error envelope.

The automated tests cover deterministic sensor generation, exact zero-noise
dead reckoning, recorded failure masks and VO dropout, covariance validity,
adaptive response, end-to-end artifact generation, and Monte Carlo aggregation.

```bash
python3 -m pytest -q
```

Audit a finished motion study and reproduce trial zero in all 50 cells:

```bash
python3 scripts/validate_motion_results.py results/motion_generalization
```

This checks source hashes, the complete trial grid, recorded seeds, pairing,
failure flags, and cell statistics, then checks every metric on the reproduced
trials. It saves `validation_audit.json` alongside the study outputs.

## Motion-generalization study

The main simulation question is: **Does adaptive-confidence wheel–IMU–VO
fusion reduce localization drift across changing sensor reliability and
different rover motion patterns?** This workflow is simulation-only.

The ten named families are:

| Family | Motion |
| --- | --- |
| `straight` | Nearly straight, small speed and heading variation |
| `gentle_weave` | Low-amplitude sinusoidal steering |
| `s_turn` | One smooth positive turn followed by a negative turn |
| `tight_turns` | Stronger repeated curves at reduced speed |
| `stop_go` | Four smooth speed cycles approaching zero; steering slows with speed |
| `variable_speed` | Larger smooth speed variation with moderate steering |
| `sustained_left` | One long positive steering interval |
| `alternating_turns` | Four smooth alternating steering intervals |
| `figure_eight` | Two opposing curved lobes |
| `mixed_reference` | Original velocity profile and deliberate turning intervals |

`generate_ground_truth(config)` and the existing scripts retain the original
deterministic reference path. The extended API is
`generate_ground_truth(config, trajectory_family="s_turn", trajectory_seed=123)`.
Seeded variants draw speed and turn scales in `[0.85, 1.15]`, a phase in
`[-0.3, 0.3]` radians, and a timing shift in `[-0.025, 0.025]` of duration;
each profile uses the parameters relevant to its shape. Initial pose remains
configured explicitly. Forward speed is nonnegative and steering is capped
at 0.45 rad/s. Position uses the original midpoint-yaw integration. Yaw is
continuous modulo its `[-pi, pi)` representation. The reference family retains
its original steering-rate steps; other profiles use smooth transitions.

One **paired trial** generates one ground truth and one set of measurements,
then supplies the same measurement object to all four estimators. The adaptive
filter uses residuals, VO quality, and VO availability. Degradation masks are
used only for evaluation and plotting. The known initial pose is shared by all
estimators; ground truth is never used as a measurement.

The estimator implementation and adaptive settings are frozen: residual
threshold 2 sigma, smoothing 0.6 s, wheel gain 2.5, VO gain 3.0, maximum scale
80. Neither this study nor its pilot tunes those values. IMU covariance is
not adapted; IMU degradation remains a separate limitation.

### Pilot and full runs

Run the small development pilot (8 paired trials, 32 estimator executions):

```bash
python3 scripts/run_monte_carlo.py \
  --trials 2 --trajectory-families straight s_turn \
  --scenarios nominal combined --severities 1.0 --seed 101 --workers 4 \
  --output results/motion_generalization_pilot
```

Run validation with 50 trials in every family-condition cell (2,500 paired
trials and 10,000 estimator executions):

```bash
python3 scripts/run_monte_carlo.py \
  --trials 50 --trajectory-families all \
  --scenarios nominal wheel_slip visual_degradation imu_degradation combined \
  --severities 1.0 --seed 7 --workers 6 \
  --output results/motion_generalization_validation50
```

Run the final evaluation using a separate base seed, 100 trials per cell
(5,000 paired trials and 20,000 estimator executions):

```bash
python3 scripts/run_monte_carlo.py \
  --trials 100 --trajectory-families all \
  --scenarios nominal wheel_slip visual_degradation imu_degradation combined \
  --severities 1.0 --seed 20261207 --workers 6 \
  --output results/motion_generalization
```

`--workers 1` runs serially; worker count does not change the trials or output
ordering. The CLI limits BLAS threads per worker unless already configured in
the environment. All runs use 60 seconds at 20 Hz. Multiple values for
`--severities` add separate condition cells. Omitting `--trajectory-families`
keeps the original Monte Carlo workflow and seed scheme. The expanded runner
requires a new or empty output directory; choose a new directory when rerunning
these commands. The original `results/monte_carlo/` is preserved.

### Seeds and reproducing a trial

The versioned seed scheme hashes a compact JSON array with SHA-256:

```text
["motion-v1", stream, base_seed, family, scenario, float(severity).hex(), trial]
```

The first eight digest bytes, interpreted as an unsigned big-endian integer,
form the NumPy seed. `stream` is `"trajectory"` or `"sensor"`. Separate NumPy
generators ensure trajectory draws never consume sensor random draws. Seeds
are independent of family ordering, requested subsets, worker count, and total
trial count. Conditions use distinct trajectories and noise draws. Changing
truth necessarily changes the measured signal, but a fixed sensor seed preserves
the stochastic noise, bias, quality, and dropout draws for a fixed condition.
CSV seeds are 64-bit integers: read them as strings or integers, not spreadsheet
floating-point numbers.

For example, derive and run final-study trial 0 for `s_turn` / `wheel_slip`:

```bash
PYTHONPATH=src python3 - <<'PY'
from pathlib import Path
from rover_odometry.config import ExperimentConfig, scenario_config
from rover_odometry.experiment import run_update2_experiment
from rover_odometry.motion_statistics import trial_seeds

trajectory_seed, sensor_seed = trial_seeds(20261207, "s_turn", "wheel_slip", 1.0, 0)
run_update2_experiment(ExperimentConfig(
    seed=sensor_seed, trajectory_family="s_turn", trajectory_seed=trajectory_seed,
    scenario=scenario_config("wheel_slip", 1.0),
    output_dir=Path("results/reproduce_s_turn_wheel_slip_0"),
))
PY
```

Alternatively use recorded CSV values directly:

```bash
python3 scripts/run_update2.py --trajectory-family s_turn \
  --trajectory-seed TRAJECTORY_SEED --seed SENSOR_SEED \
  --scenario wheel_slip --severity 1.0 --output results/reproduced_trial
```

Replace the two uppercase placeholders with the corresponding integer values.
The single-run `metrics.json` includes trajectory metadata and full configuration.

### Results and interpretation

Each expanded run saves:

- `trial_metrics.csv`: four rows per trial, all existing metrics, both seeds,
  base seed, family, condition, severity, trial ID, trajectory parameters,
  actual duration, dt, path length, initial pose, and failure flags.
- `run_manifest.json`: complete configuration, source SHA-256 hashes, Python
  and NumPy versions, seed scheme, frozen settings, status, and elapsed time.
- `summary.json`: groups by condition, family, estimator, and family × condition;
  pooled and nominal comparisons; best/worst cells; family consistency counts.
- `ate_summary.png`, `ate_by_family.png`, `ate_by_family_condition.png`:
  mean ATE comparisons with approximate 95% error bars (`±1.96 SE`).
- `generalization_heatmap.png`: mean paired percentage improvement per cell.
- `representatives/`: at most six preselected first-trial examples with truth,
  fixed/adaptive paths, position errors, degradation intervals, and covariance
  scales. Selection does not depend on estimator performance.

Each metric group includes mean, median, sample standard deviation, and 95th
percentile. Recovery time excludes unrecovered trials (blank/JSON null);
its statistics describe only observed recoveries, not all trials. A failure
means ATE > 5 m or final drift > 20% of path length. Numerical exceptions abort
the experiment and record failure in the manifest rather than dropping trials.

Paired differences are **fixed ATE minus adaptive ATE**, so positive means
adaptive improves. The `paired` section records absolute differences, relative
percentages, medians, win rates, both failure rates, and 95% percentile bootstrap
intervals for the *mean* absolute and relative improvements. Bootstrap uses
2,000 deterministic resamples, preserving pairs and resampling within each
family-condition cell for pooled summaries. These intervals describe sensor
and parameter variation within the selected synthetic families; they do not
establish performance on arbitrary unseen motions. Intervals are unadjusted
for multiple comparisons; two-trial pilot intervals are only diagnostic.

`relative_improvement_percent.mean` averages trial percentages.
`ratio_of_means_improvement_percent` compares the pooled ATE means; they can
differ and should not be interchanged. Heatmap stars mark a paired percentage
interval that excludes zero. `consistency` counts families with positive mean
absolute improvement and families whose absolute-difference interval is fully
positive. Check these counts alongside pooled results before claiming motion
generalization. Nominal penalties appear as negative improvements; the separate
`nominal` summary makes even small penalties visible. Best/worst cells are
ranked by mean paired percentage improvement.

Validation includes deterministic family generation, exact legacy profiles,
physical continuity, random-stream separation, identical estimator inputs,
oracle-mask access rejection, covariance validity, grid completeness,
single-trial reproduction, paired arithmetic, and overwrite protection:

```bash
python3 -m pytest -q
```
