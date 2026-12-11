"""Create paper figures/tables from saved study data; do not rerun experiments."""
from pathlib import Path
import csv
import hashlib
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rover_odometry.config import SimulationConfig
from rover_odometry.simulation import generate_ground_truth

OUT = ROOT / "paper" / "final_assets"
OUT.mkdir(exist_ok=True)
summary = json.loads((ROOT / "results/motion_generalization/summary.json").read_text())
manifest = json.loads((ROOT / "results/motion_generalization/run_manifest.json").read_text())
with (ROOT / "results/motion_generalization/trial_metrics.csv").open() as f:
    rows = list(csv.DictReader(f))
estimators = ["wheel_only", "wheel_imu_ekf", "fixed_vo_ekf", "adaptive_vo_ekf"]
conditions = manifest["scenarios"]
families = manifest["trajectory_families"]
labels = ["Nominal", "Wheel slip", "Visual degradation", "IMU degradation", "Combined"]

# Check the statistics used in the paper directly against the saved raw rows.
assert len(rows) == 20000
for condition in conditions:
    for estimator in estimators:
        values = np.array([float(r["ate_rmse_m"]) for r in rows
                           if r["scenario"] == condition and r["estimator"] == estimator])
        assert len(values) == 1000
        assert np.isclose(values.mean(), summary["conditions"][condition]["estimators"][estimator]["ate_rmse_m"]["mean"], atol=1e-12)
for source, expected in manifest["source_sha256"].items():
    assert hashlib.sha256((ROOT / "src/rover_odometry" / source).read_bytes()).hexdigest() == expected, source

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"],
                     "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8,
                     "xtick.labelsize": 7, "ytick.labelsize": 7,
                     "legend.fontsize": 7, "pdf.fonttype": 42, "ps.fonttype": 42})

# Recorded nominal trial zero, one path per family; aspect ratio is equal per panel.
fig, axes = plt.subplots(2, 5, figsize=(7.16, 2.75), layout="constrained")
for ax, family in zip(axes.flat, families):
    r = next(r for r in rows if r["trajectory_family"] == family and r["scenario"] == "nominal" and r["trial"] == "0")
    truth = generate_ground_truth(SimulationConfig(), family, int(r["trajectory_seed"]))
    ax.plot(truth.x_m, truth.y_m, color="#205a99", lw=1.2)
    ax.plot(truth.x_m[0], truth.y_m[0], "o", color="#222222", ms=2)
    ax.set(title=family.replace("_", " ").capitalize(), xlabel="Position x (m)", ylabel="Position y (m)")
    ax.set_aspect("equal", adjustable="datalim")
    ax.grid(alpha=.2)
fig.savefig(OUT / "trajectory_families.pdf")
plt.close(fig)

# Replot the original development demonstration with legible paper-scale text.
data = np.genfromtxt(ROOT / "results/update2/trajectories.csv", delimiter=",", names=True)
fig, axes = plt.subplots(1, 3, figsize=(7.16, 2.25), layout="constrained")
colors = {"wheel_only":"#888888", "wheel_imu_ekf":"#b6771d", "fixed_vo_ekf":"#bb3344", "adaptive_vo_ekf":"#1764aa"}
names = {"wheel_only":"Wheel", "wheel_imu_ekf":"Wheel + IMU", "fixed_vo_ekf":"Fixed + VO", "adaptive_vo_ekf":"Adaptive + VO"}
axes[0].plot(data["truth_x_m"], data["truth_y_m"], color="black", lw=1.5, label="Truth")
for key in estimators:
    axes[0].plot(data[key+"_x_m"], data[key+"_y_m"], color=colors[key], lw=.9, label=names[key])
    err = np.hypot(data[key+"_x_m"]-data["truth_x_m"], data[key+"_y_m"]-data["truth_y_m"])
    axes[1].plot(data["time_s"], err, color=colors[key], lw=.9)
axes[0].set(xlabel="Position x (m)", ylabel="Position y (m)", title="(a) Estimated paths")
axes[0].set_aspect("equal", adjustable="datalim")
axes[0].legend(loc="upper left", framealpha=.8, fontsize=6)
axes[1].set(xlabel="Time (s)", ylabel="Position error (m)", title="(b) Accumulated error")
axes[2].plot(data["time_s"],data["wheel_covariance_scale"],label="Wheel", color="#b6771d")
axes[2].plot(data["time_s"],data["visual_covariance_scale"],label="Visual", color="#1764aa")
axes[2].set(xlabel="Time (s)", ylabel="Covariance multiplier", title="(c) Adaptive response")
axes[2].legend()
for ax in axes: ax.grid(alpha=.2)
fig.savefig(OUT / "development_example.pdf")
plt.close(fig)

values = np.array([[summary["condition_trajectory_family"][f][c]["paired"]["relative_improvement_percent"]["mean"] for c in conditions] for f in families])
fig, ax = plt.subplots(figsize=(3.48, 3.25), layout="constrained")
im=ax.imshow(values, cmap="RdBu", norm=TwoSlopeNorm(vmin=-90,vcenter=0,vmax=90), aspect="auto")
ax.set_xticks(range(5), ["Nominal","Wheel","Visual","IMU","Combined"], rotation=35, ha="right")
ax.set_yticks(range(10),[f.replace("_"," ").capitalize() for f in families])
for i in range(10):
    for j in range(5):
        value = values[i,j]
        label = f"{value:.2f}" if -0.05 < value < 0 else f"{value:.1f}"
        ax.text(j,i,label,ha="center",va="center",fontsize=7,color="white" if abs(value)>52 else "black")
fig.colorbar(im, ax=ax, fraction=.045, pad=.03, label="Mean paired improvement (%)")
fig.savefig(OUT / "family_improvement.pdf")
plt.close(fig)

lines=[]
for c, label in zip(conditions, labels):
    v=summary["conditions"][c]
    means=[v["estimators"][e]["ate_rmse_m"]["mean"] for e in estimators]
    lines.append(label+" & "+" & ".join(f"{x:.3f}" for x in means)+r" \\")
(OUT/"condition_rows.tex").write_text("\\newcommand{\\conditionrows}{%\n"+"\n".join(lines)+"\n}\n")
lines=[]
for c,label in zip(conditions, labels):
    p=summary["conditions"][c]["paired"]
    lo,hi=p["absolute_mean_improvement_ci95_m"]
    digits = 5 if c == "nominal" else 4
    lines.append(f"{label} & {p['absolute_improvement_m']['mean']:.{digits}f} & [{lo:.{digits}f}, {hi:.{digits}f}] & {p['relative_improvement_percent']['mean']:.2f}"+r" \\")
(OUT/"paired_rows.tex").write_text("\\newcommand{\\pairedrows}{%\n"+"\n".join(lines)+"\n}\n")
evidence={"main_paired_trials":5000,"mean_ate_by_estimator":{e:summary["overall"]["estimators"][e]["ate_rmse_m"]["mean"] for e in estimators},
          "paired":summary["overall"]["paired"],"source_hashes_match":True,"condition_means_match_raw_csv":True,
          "inputs":{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/"results/motion_generalization/summary.json",ROOT/"results/motion_generalization/trial_metrics.csv",ROOT/"results/update2/trajectories.csv"]}}
(OUT/"evidence.json").write_text(json.dumps(evidence,indent=2)+"\n")
print("Verified all 20 condition/estimator means and source hashes; wrote three figures and two table fragments.")
