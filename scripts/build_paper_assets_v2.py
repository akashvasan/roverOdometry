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

OUT = ROOT / "paper" / "final_assets_v2"
OUT.mkdir(exist_ok=True)
summary = json.loads((ROOT / "results/motion_generalization/summary.json").read_text())
manifest = json.loads((ROOT / "results/motion_generalization/run_manifest.json").read_text())
with (ROOT / "results/motion_generalization/trial_metrics.csv").open() as f:
    rows = list(csv.DictReader(f))
estimators = ["wheel_only", "wheel_imu_ekf", "fixed_vo_ekf", "adaptive_vo_ekf"]
conditions = manifest["scenarios"]
families = manifest["trajectory_families"]
labels = ["Nominal", "Wheel slip", "Visual degradation", "IMU degradation", "Combined"]
family_labels = {f: f.replace("_", " ").capitalize() for f in families}
family_labels.update(s_turn="S-turn", stop_go="Stop-and-go", figure_eight="Figure-eight")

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
fig = plt.figure(figsize=(7.16, 3.85))
axes = [fig.add_axes([.065 + .195*(i % 5), .755 - .34*(i // 5), .145, .205]) for i in range(10)]
recorded_truth = {}
for ax, family in zip(axes, families):
    r = next(r for r in rows if r["trajectory_family"] == family and r["scenario"] == "nominal" and r["trial"] == "0")
    truth = generate_ground_truth(SimulationConfig(), family, int(r["trajectory_seed"]))
    recorded_truth[family] = truth
    ax.plot(truth.x_m, truth.y_m, color="#205a99", lw=1.2)
    ax.plot(truth.x_m[0], truth.y_m[0], "o", color="#222222", ms=2)
    ax.set(title=family_labels[family], xlabel="x (m)", ylabel="y (m)")
    ax.set_aspect("equal", adjustable="datalim")
    ax.grid(alpha=.2)
for j, family in enumerate(["stop_go", "variable_speed"]):
    ax = fig.add_axes([.075 + .51*j, .105, .385, .15])
    truth = recorded_truth[family]
    ax.plot(truth.time_s, truth.velocity_mps, color="#205a99", lw=1.2)
    ax.set(title=family_labels[family] + " speed", xlabel="Time (s)", ylabel="Speed (m/s)", xlim=(0,60))
    ax.grid(alpha=.2)
fig.savefig(OUT / "trajectory_families.pdf")
plt.close(fig)

# Replot the original development demonstration with legible paper-scale text.
data = np.genfromtxt(ROOT / "results/update2/trajectories.csv", delimiter=",", names=True)
fig, axes = plt.subplots(1, 3, figsize=(7.16, 2.65), layout="constrained")
colors = {"wheel_only":"#888888", "wheel_imu_ekf":"#b6771d", "fixed_vo_ekf":"#bb3344", "adaptive_vo_ekf":"#1764aa"}
names = {"wheel_only":"Wheel", "wheel_imu_ekf":"Wheel + IMU", "fixed_vo_ekf":"Fixed + VO", "adaptive_vo_ekf":"Adaptive + VO"}
styles = {"wheel_only": (0,(4,2)), "wheel_imu_ekf": (0,(4,1,1,1)), "fixed_vo_ekf": (0,(1,1)), "adaptive_vo_ekf": "-"}
axes[0].plot(data["truth_x_m"], data["truth_y_m"], color="black", lw=1.5, label="Truth")
for key in estimators:
    axes[0].plot(data[key+"_x_m"], data[key+"_y_m"], color=colors[key], lw=1.1, ls=styles[key], label=names[key])
    err = np.hypot(data[key+"_x_m"]-data["truth_x_m"], data[key+"_y_m"]-data["truth_y_m"])
    axes[1].plot(data["time_s"], err, color=colors[key], lw=1.1, ls=styles[key])
axes[0].set(xlabel="Position x (m)", ylabel="Position y (m)", title="(a) Estimated paths")
axes[0].set_aspect("equal", adjustable="datalim")
axes[0].legend(loc="upper left", framealpha=.9, fontsize=7)
axes[1].set(xlabel="Time (s)", ylabel="Position error (m)", title="(b) Position error over time")
axes[2].plot(data["time_s"],data["wheel_covariance_scale"],label="Wheel", color="#b6771d", ls="--")
axes[2].plot(data["time_s"],data["visual_covariance_scale"],label="Visual", color="#1764aa")
axes[2].set(xlabel="Time (s)", ylabel="Covariance multiplier", title="(c) Adaptive response")
axes[2].legend()
for ax in axes[1:]:
    ax.set_xlim(0, 60)
    for lo,hi,label,y in [(15,27,"Wheel",1.02),(25.2,43.2,"VO",1.10),(33,51,"IMU",1.18)]:
        ax.axvspan(lo,hi, color="#777777", alpha=.045, zorder=0)
        ax.plot([lo,hi],[y,y],transform=ax.get_xaxis_transform(),color="#555555",lw=1.5,clip_on=False)
        ax.text((lo+hi)/2,y+.01,label,transform=ax.get_xaxis_transform(),ha="center",va="bottom",fontsize=7)
    ax.set_title(ax.get_title(),pad=36)
for ax in axes: ax.grid(alpha=.2)
fig.savefig(OUT / "development_example.pdf")
plt.close(fig)

values = np.array([[summary["condition_trajectory_family"][f][c]["paired"]["relative_improvement_percent"]["mean"] for c in conditions] for f in families])
fig, ax = plt.subplots(figsize=(3.48, 3.25), layout="constrained")
im=ax.imshow(values, cmap="RdBu", norm=TwoSlopeNorm(vmin=-90,vcenter=0,vmax=90), aspect="auto")
ax.set_xticks(range(5), ["Nominal","Wheel","Visual","IMU","Combined"], rotation=35, ha="right")
ax.set_yticks(range(10),[family_labels[f] for f in families])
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
    displayed = [f"{x:.3f}" for x in means]
    best = min(float(v) for v in displayed)
    cells = [r"\textbf{"+v+"}" if float(v)==best else v for v in displayed]
    lines.append(label+" & "+" & ".join(cells)+r" \\")
(OUT/"condition_rows.tex").write_text("\\newcommand{\\conditionrows}{%\n"+"\n".join(lines)+"\n}\n")
lines=[]
for c,label in zip(conditions, labels):
    p=summary["conditions"][c]["paired"]
    lo,hi=p["absolute_mean_improvement_ci95_m"]
    digits = 2 if c == "nominal" else 1
    lines.append(f"{label} & {1000*p['absolute_improvement_m']['mean']:.{digits}f} & [{1000*lo:.{digits}f}, {1000*hi:.{digits}f}] & {p['relative_improvement_percent']['mean']:.2f}"+r" \\")
(OUT/"paired_rows.tex").write_text("\\newcommand{\\pairedrows}{%\n"+"\n".join(lines)+"\n}\n")
evidence={"main_paired_trials":5000,"mean_ate_by_estimator":{e:summary["overall"]["estimators"][e]["ate_rmse_m"]["mean"] for e in estimators},
          "paired":summary["overall"]["paired"],"source_hashes_match":True,"condition_means_match_raw_csv":True,
          "inputs":{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/"results/motion_generalization/summary.json",ROOT/"results/motion_generalization/trial_metrics.csv",ROOT/"results/update2/trajectories.csv"]}}
(OUT/"evidence.json").write_text(json.dumps(evidence,indent=2)+"\n")

# All added results are computed from the original paired rows, not new estimator runs.
reliability, secondary, additions = [], [], {}
for c, label in zip(conditions, labels):
    by_est = {e: [r for r in rows if r["scenario"]==c and r["estimator"]==e]
              for e in ["fixed_vo_ekf", "adaptive_vo_ekf"]}
    pairs = {}
    for e, selected in by_est.items():
        assert len(selected)==1000
        for r in selected:
            key=(r["trajectory_family"],int(r["trial"]))
            assert e not in pairs.setdefault(key,{})
            pairs[key][e]=r
            expected_failure = float(r["ate_rmse_m"])>5 or float(r["relative_final_drift_percent"])>20
            assert expected_failure==(r["failure"].lower() in ("true","1"))
    assert len(pairs)==1000 and all(len(p)==2 for p in pairs.values())
    differences=np.array([float(p["fixed_vo_ekf"]["ate_rmse_m"])-float(p["adaptive_vo_ekf"]["ate_rmse_m"]) for p in pairs.values()])
    percentages=np.array([100*(float(p["fixed_vo_ekf"]["ate_rmse_m"])-float(p["adaptive_vo_ekf"]["ate_rmse_m"]))/float(p["fixed_vo_ekf"]["ate_rmse_m"]) for p in pairs.values()])
    assert np.isclose(differences.mean(),summary["conditions"][c]["paired"]["absolute_improvement_m"]["mean"],atol=1e-12)
    assert np.isclose(percentages.mean(),summary["conditions"][c]["paired"]["relative_improvement_percent"]["mean"],atol=1e-12)
    wins=sum(float(p["adaptive_vo_ekf"]["ate_rmse_m"])<float(p["fixed_vo_ekf"]["ate_rmse_m"]) for p in pairs.values())
    failures={e:sum(r["failure"].lower() in ("true","1") for r in rr) for e,rr in by_est.items()}
    metrics={e:{m:float(np.mean([float(r[m]) for r in rr])) for m in ["final_position_error_m","yaw_rmse_deg"]} for e,rr in by_est.items()}
    reliability.append(f"{label} & {wins/10:.1f} & {failures['fixed_vo_ekf']/10:.1f} & {failures['adaptive_vo_ekf']/10:.1f}"+r" \\")
    values=[metrics[e][m] for m in ["final_position_error_m","yaw_rmse_deg"] for e in ["fixed_vo_ekf","adaptive_vo_ekf"]]
    secondary.append(label+" & "+" & ".join(f"{v:.3f}" for v in values)+r" \\")
    additions[c]={"wins":wins,"trials":1000,"failures":failures,"metrics":metrics,"largest_ate_increase_m":max(0.,float(-differences.min()))}
for name, lines in [("reliability",reliability),("secondary",secondary)]:
    (OUT/f"{name}_rows.tex").write_text("\\newcommand{\\"+name+"rows}{%\n"+"\n".join(lines)+"\n}\n")

# Post hoc motion descriptors: left-endpoint integral over [15,27) s.
motion={}
for family in families:
    selected=[r for r in rows if r["scenario"]=="wheel_slip" and r["estimator"]=="fixed_vo_ekf" and r["trajectory_family"]==family]
    descriptors=[]
    for r in selected:
        truth=generate_ground_truth(SimulationConfig(),family,int(r["trajectory_seed"]))
        mask=(truth.time_s[:-1]>=15)&(truth.time_s[:-1]<27)
        descriptors.append([np.mean(truth.velocity_mps[:-1][mask]),np.sum(truth.velocity_mps[:-1][mask]*np.diff(truth.time_s)[mask]),np.mean(np.abs(truth.yaw_rate_rps[:-1][mask]))])
    mean=np.mean(descriptors,axis=0)
    motion[family]=dict(zip(["mean_speed_mps","fault_interval_distance_m","mean_absolute_yaw_rate_rps"],map(float,mean)))
evidence["v2_added_results"]=additions
evidence["wheel_fault_motion_descriptors"]=motion
(OUT/"evidence.json").write_text(json.dumps(evidence,indent=2)+"\n")
print("Verified source hashes, 20 ATE means, 5,000 pairs and failure flags; wrote v2 figures, four tables and motion descriptors.")
