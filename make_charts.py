"""
make_charts.py - Parts 5 and 6 of the BOSS capstone.
Runs the scenarios (S0-S4) and the sensitivity analysis, then saves:
  results/scenario_comparison.csv   results/sensitivity.csv
  figures/fig1_scenarios.png        figures/fig2_assessment_queue.png
  figures/fig3_sensitivity.png      figures/D4_dashboard.png
Run:  python make_charts.py      (takes about 1-2 minutes)
"""
import os
import csv
import textwrap
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from boss_sim import (replicate, summarize, mean_series, clock,
                      STATIONS, FIVE_PM)

N_SCEN = 300      # replications per scenario
N_SENS = 60       # replications per sensitivity point
os.makedirs("figures", exist_ok=True)
os.makedirs("results", exist_ok=True)

GRAY, BLUE, RED, GREEN = "#9aa5b1", "#1f4e9c", "#c0392b", "#2e8b57"


def season_cost(assessors=6, online=False, appointments=False):
    """Season cost in pesos: P900 x 13 days per EXTRA assessor + one-time costs."""
    return (max(0, assessors - 6) * 900 * 13
            + (150_000 if online else 0) + (50_000 if appointments else 0))


def wilson(p_pct, n, z=1.96):
    """95% Wilson interval for a proportion given in percent."""
    p = p_pct / 100.0
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return 100 * (c - h), 100 * (c + h)


def half_width(t):
    return (t[2] - t[1]) / 2


# ------------------------------------------------------------------ scenarios
def find_s1():
    """S1: smallest number of assessors meeting the avg-time and 2-hour targets."""
    for a in range(6, 15):
        s = summarize(replicate(N_SCEN, assessors=a))
        if s["targets"]["avg<=45"] and s["targets"]["95%<=2h"]:
            return a
    return None


S1_A = find_s1()
SCENARIOS = {
    "S0 Baseline":              (dict(), season_cost()),
    f"S1 {S1_A} assessors":     (dict(assessors=S1_A), season_cost(S1_A)),
    "S2 e-BOSS 40%":            (dict(adoption=0.4), season_cost(online=True)),
    "S3 Appointments":          (dict(even_arrivals=True), season_cost(appointments=True)),
    "S4 e-BOSS 40% + 7 assessors": (dict(adoption=0.4, assessors=7),
                                    season_cost(7, online=True)),
}
RECOMMENDED = "S4 e-BOSS 40% + 7 assessors"

print("Running scenarios...")
reps, summ = {}, {}
for name, (cfg, cost) in SCENARIOS.items():
    reps[name] = replicate(N_SCEN, **cfg)
    summ[name] = summarize(reps[name])
    print("  done", name)

header = ["Scenario", "Season cost (PHP)", "Avg time (min)", "CI low", "CI high",
          "% within 2h", "Last release (mean)", "% days done by 5PM", "5PM CI low", "5PM CI high",
          "Target avg<=45", "Target 95% in 2h", "Target done by 5PM (>=95% of days)"]
for n in STATIONS:
    header += [f"{n} util %", f"{n} avg queue", f"{n} max queue"]
rows = []
for name, (cfg, cost) in SCENARIOS.items():
    s = summ[name]
    row = [name, cost, round(s["avg_time"][0], 1), round(s["avg_time"][1], 1),
           round(s["avg_time"][2], 1), round(s["pct_2h"][0], 1),
           clock(s["last_release"][0]), round(s["pct_reps_done_by_5pm"], 1),
           round(wilson(s["pct_reps_done_by_5pm"], N_SCEN)[0], 1),
           round(wilson(s["pct_reps_done_by_5pm"], N_SCEN)[1], 1),
           "YES" if s["targets"]["avg<=45"] else "NO",
           "YES" if s["targets"]["95%<=2h"] else "NO",
           "YES" if s["targets"]["done_by_5pm"] else "NO"]
    for n in STATIONS:
        row += [round(s[f"util_{n}"][0], 1), round(s[f"avgq_{n}"][0], 2),
                round(s[f"maxq_{n}"][0], 1)]
    rows.append(row)
with open("results/scenario_comparison.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(header)
    w.writerows(rows)

# ------------------------------------------------------------ sensitivity
print("Running sensitivity analysis...")
S4_CFG = SCENARIOS[RECOMMENDED][0]
S2_CFG = SCENARIOS["S2 e-BOSS 40%"][0]
sens_rows, sens = [], {}


def run_sens(factor, level, label, cfg):
    s = summarize(replicate(N_SENS, **cfg))
    sens.setdefault((factor, label), []).append((level, s))
    sens_rows.append([factor, level, label, round(s["avg_time"][0], 1),
                      round(s["avg_time"][1], 1), round(s["avg_time"][2], 1),
                      round(s["pct_2h"][0], 1), round(s["pct_reps_done_by_5pm"], 1)])


for p in (0.05, 0.10, 0.15, 0.20, 0.25):
    run_sens("Missing-documents rate", p, "S0 Baseline", dict(p_missing=p))
    run_sens("Missing-documents rate", p, "S4 (to-be design)", dict(S4_CFG, p_missing=p))
for m in (0.8, 0.9, 1.0, 1.1, 1.2):
    run_sens("Arrival volume", m, "S0 Baseline", dict(arrival_mult=m))
    run_sens("Arrival volume", m, "S4 (to-be design)", dict(S4_CFG, arrival_mult=m))
for a in (0.2, 0.4, 0.6):
    run_sens("Online adoption", a, "S2 e-BOSS", dict(adoption=a))
    run_sens("Online adoption", a, "S4 (to-be design)", dict(S4_CFG, adoption=a))
with open("results/sensitivity.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Factor", "Level", "Scenario", "Avg time (min)", "CI low", "CI high",
                "% within 2h", "% days done by 5PM"])
    w.writerows(sens_rows)


# ------------------------------------------------------------------ charts
def tick_label(n):
    code, rest = n.split(" ", 1)
    return code + "\n" + "\n".join(textwrap.wrap(rest, 12))


def bar_colors(names):
    return [BLUE if n == RECOMMENDED else GRAY for n in names]


def draw_bar_time(ax, small=False):
    names = list(SCENARIOS)
    vals = [summ[n]["avg_time"][0] for n in names]
    errs = [half_width(summ[n]["avg_time"]) for n in names]
    ax.bar(range(len(names)), vals, yerr=errs, capsize=4, color=bar_colors(names))
    ax.axhline(45, color=RED, ls="--", lw=1.2)
    ax.text(len(names) - 0.5, 46.5, "Mayor's target: 45 min", color=RED, ha="right", fontsize=8)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels([n.split(" ", 1)[0] for n in names] if small else
                       [tick_label(n) for n in names], fontsize=8)
    ax.set_ylabel("Average time in BOSS (minutes)")
    ax.set_ylim(bottom=0)
    ax.set_title("Average time in BOSS (bars = mean, whiskers = 95% CI)", fontsize=10)
    for i, v in enumerate(vals):
        ax.text(i, v + errs[i] + 1.5, f"{v:.0f}", ha="center", fontsize=8)


def draw_bar_5pm(ax, small=False):
    names = list(SCENARIOS)
    vals = [summ[n]["pct_reps_done_by_5pm"] for n in names]
    lo = [v - wilson(v, N_SCEN)[0] for v in vals]
    hi = [wilson(v, N_SCEN)[1] - v for v in vals]
    ax.bar(range(len(names)), vals, yerr=[lo, hi], capsize=4, color=bar_colors(names))
    ax.axhline(95, color=RED, ls="--", lw=1.2)
    ax.text(-0.45, 96.5, "95% of days", color=RED, ha="left", fontsize=8)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels([n.split(" ", 1)[0] for n in names] if small else
                       [tick_label(n) for n in names], fontsize=8)
    ax.set_ylabel("% of simulated days")
    ax.set_ylim(0, 105)
    ax.set_title("Days when the last applicant is released by 5:00 PM (whiskers = 95% CI)", fontsize=10)
    for i, v in enumerate(vals):
        ax.text(i, min(v + hi[i] + 1.5, 101), f"{v:.0f}%", ha="center", fontsize=8)


def hour_ticks(ax):
    ax.set_xticks([0, 1, 2, 3, 4, 5, 6, 7, 8, 9])
    ax.set_xticklabels(["8 AM", "9", "10", "11", "12 PM", "1", "2", "3", "4", "5 PM"], fontsize=8)


def draw_queue(ax):
    for n in SCENARIOS:
        grid, q = mean_series(reps[n], upto=600, step=5)
        x = np.array(grid) / 60.0
        ax.plot(x, q, lw=2.2 if n == RECOMMENDED else 1.4,
                color=BLUE if n == RECOMMENDED else None, label=n)
    ax.axvline(8, color="gray", ls=":", lw=1)
    ax.text(8.05, ax.get_ylim()[1] * 0.92, "gate closes 4 PM", fontsize=8, color="gray")
    hour_ticks(ax)
    ax.set_xlim(0, 10)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Time of day")
    ax.set_ylabel("People waiting for assessment")
    ax.set_title("Assessment queue length over the day (mean of simulated days)", fontsize=10)
    ax.legend(fontsize=7, loc="upper left")


def draw_sens(ax, factor, xlabel, fmt):
    for (fac, label), pts in sens.items():
        if fac != factor:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1]["avg_time"][0] for p in pts]
        es = [half_width(p[1]["avg_time"]) for p in pts]
        ax.errorbar(xs, ys, yerr=es, marker="o", capsize=3, label=label,
                    color=BLUE if "S4" in label else None,
                    lw=2.2 if "S4" in label else 1.4)
    ax.axhline(45, color=RED, ls="--", lw=1)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Average time in BOSS (min)")
    ax.set_ylim(bottom=0)
    ax.set_xticks(sorted({p[0] for (fac, _), pts in sens.items() if fac == factor for p in pts}))
    ax.set_xticklabels([fmt(v) for v in ax.get_xticks()], fontsize=8)
    ax.set_title(f"Sensitivity: {factor.lower()}", fontsize=10)
    ax.legend(fontsize=7)


# Figure 1
fig, axs = plt.subplots(1, 2, figsize=(13, 4.8))
draw_bar_time(axs[0]); draw_bar_5pm(axs[1])
fig.tight_layout(); fig.savefig("figures/fig1_scenarios.png", dpi=170); plt.close(fig)

# Figure 2
fig, ax = plt.subplots(figsize=(10, 4.8))
draw_queue(ax)
fig.tight_layout(); fig.savefig("figures/fig2_assessment_queue.png", dpi=170); plt.close(fig)

# Figure 3
fig, axs = plt.subplots(1, 3, figsize=(15, 4.4))
draw_sens(axs[0], "Missing-documents rate", "Missing-documents rate", lambda v: f"{v:.0%}")
draw_sens(axs[1], "Arrival volume", "Arrival volume vs. normal", lambda v: f"{(v - 1):+.0%}")
draw_sens(axs[2], "Online adoption", "Share of applicants using e-BOSS", lambda v: f"{v:.0%}")
fig.tight_layout(); fig.savefig("figures/fig3_sensitivity.png", dpi=170); plt.close(fig)

# D4 one-page dashboard
rec = summ[RECOMMENDED]
fig = plt.figure(figsize=(16, 10))
gs = fig.add_gridspec(3, 4, height_ratios=[0.7, 2.2, 2.0], hspace=0.5, wspace=0.28)
kpis = [
    ("Average time in BOSS", f"{rec['avg_time'][0]:.0f} min", "target: 45 min or less",
     rec["targets"]["avg<=45"]),
    ("Finished within 2 hours", f"{rec['pct_2h'][0]:.1f}%", "target: 95% or more",
     rec["targets"]["95%<=2h"]),
    ("Days done by 5:00 PM", f"{rec['pct_reps_done_by_5pm']:.0f}%", "target: no overtime (95% of days)",
     rec["targets"]["done_by_5pm"]),
    ("Season cost", f"P{SCENARIOS[RECOMMENDED][1]:,}", "one-time + season cost",
     True),
]
for i, (title, val, sub, ok) in enumerate(kpis):
    ax = fig.add_subplot(gs[0, i]); ax.axis("off")
    ax.add_patch(FancyBboxPatch((0.02, 0.05), 0.96, 0.9, boxstyle="round,pad=0.02",
                                fc="white", ec=GREEN if ok else RED, lw=2.5,
                                transform=ax.transAxes))
    ax.text(0.5, 0.78, title, ha="center", fontsize=11, transform=ax.transAxes)
    ax.text(0.5, 0.42, val, ha="center", fontsize=22, weight="bold", transform=ax.transAxes)
    ax.text(0.5, 0.12, sub, ha="center", fontsize=8.5, color="gray", transform=ax.transAxes)
draw_bar_time(fig.add_subplot(gs[1, 0:2]), small=True)
draw_queue(fig.add_subplot(gs[1, 2:4]))
draw_sens(fig.add_subplot(gs[2, 0:2]), "Missing-documents rate", "Missing-documents rate", lambda v: f"{v:.0%}")
draw_sens(fig.add_subplot(gs[2, 2:4]), "Arrival volume", "Arrival volume vs. normal", lambda v: f"{(v - 1):+.0%}")
fig.suptitle(f"City of San Gabriel BOSS - January decision dashboard (scenario shown: {RECOMMENDED})",
             fontsize=15, weight="bold")
fig.text(0.5, 0.01,
         f"Uncertainty: results come from {N_SCEN} simulated days per scenario; whiskers show 95% confidence "
         f"intervals. The model's average time was within about {abs(summ['S0 Baseline']['avg_time'][0]-76)/76*100:.0f}% of the observed day "
         f"({summ['S0 Baseline']['avg_time'][0]:.1f} vs 76 min), "
         "so treat figures as estimates, not guarantees. S0-S3 are all shown, including those that miss targets.",
         ha="center", fontsize=8.5, color="dimgray", wrap=True)
fig.savefig("figures/D4_dashboard.png", dpi=170, bbox_inches="tight"); plt.close(fig)

# ---------------------------------------------------------- console summary
print("\nSCENARIO COMPARISON")
for r in rows:
    print(f"{r[0]:30s} cost P{r[1]:>9,}  avg {r[2]:5.1f} [{r[3]:.1f}, {r[4]:.1f}]  "
          f"<=2h {r[5]:5.1f}%  last {r[6]:>8s}  by5PM {r[7]:5.1f}% [{r[8]}, {r[9]}]  "
          f"targets: {r[10]}/{r[11]}/{r[12]}")
print("\nSaved: results/*.csv and figures/*.png")
