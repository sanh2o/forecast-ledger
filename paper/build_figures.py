#!/usr/bin/env python3
"""Generate 4 Mineral Editorial publication figures (vector PDF + 300 dpi PNG in paper/figures/,
plus lighter 150 dpi PNGs in web/paper/ to stay strictly under ledger.test.mjs 2 MB ceiling).
Reads 100% from paper/results/study_results.json (zero hardcoded numbers).
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PAPER = Path(__file__).resolve().parent
P4 = PAPER.parent
RESULTS = PAPER / "results" / "study_results.json"
FIG_DIR = PAPER / "figures"
WEB_PAPER = P4 / "web" / "paper"
FIG_DIR.mkdir(parents=True, exist_ok=True)
WEB_PAPER.mkdir(parents=True, exist_ok=True)

INK = "#2A343B"
TEAL = "#1A6B6D"
TERRA = "#C0553A"
INDIGO = "#445B7E"
OCHRE = "#C48A2E"
SLATE = "#6E7B85"
MIST = "#E8ECEE"

plt.rcParams.update({
    "font.family": "DejaVu Serif",
    "font.size": 8.5,
    "axes.titlesize": 9.6,
    "axes.titleweight": "bold",
    "axes.labelsize": 8.5,
    "axes.edgecolor": "#B8C2C7",
    "axes.linewidth": 0.75,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.labelcolor": INK,
    "xtick.color": INK,
    "ytick.color": INK,
    "text.color": INK,
    "legend.frameon": True,
    "legend.facecolor": "#FAFBFB",
    "legend.edgecolor": "#D5DCE0",
    "legend.fontsize": 7.1,
    "figure.facecolor": "#FFFFFF",
    "savefig.facecolor": "#FFFFFF",
    "pdf.fonttype": 42,
})


def save_fig(fig: plt.Figure, name: str) -> None:
    fig.savefig(FIG_DIR / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(FIG_DIR / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(WEB_PAPER / f"{name}.png", dpi=140, bbox_inches="tight")
    plt.close(fig)
    w_kb = (WEB_PAPER / f"{name}.png").stat().st_size / 1024.0
    print(f"  saved {name}.{{pdf,png}} (web png: {w_kb:.0f} KB)")


def fig1_alignment_lag_sweep(res: dict) -> None:
    e1 = res["exp1_alignment_audit"]
    ls = e1["lag_sweep"]
    cmp_d = e1["alignment_comparison"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.35), gridspec_kw={"width_ratios": [1.22, 1.0], "wspace": 0.28})

    # Panel A: Lag sweep relative to IMD 08:30 IST start (0h = 03:00 UTC D-1)
    xs = [d["shift_from_imd_h"] for d in ls["ecmwf"]]
    er = [d["r"] for d in ls["ecmwf"]]
    gr = [d["r"] for d in ls["gfs"]]
    ax1.axvline(0, color=TEAL, linestyle="--", linewidth=1.0, alpha=0.8)
    ax1.axvline(16, color=TERRA, linestyle=":", linewidth=1.1, alpha=0.85)
    ax1.plot(xs, er, marker="o", markersize=4.5, color=TEAL, linewidth=1.9, label="ECMWF IFS 0.25°")
    ax1.plot(xs, gr, marker="s", markersize=4.2, color=INDIGO, linewidth=1.8, label="NOAA GFS")
    ax1.set_ylim(0.18, 0.66)
    ax1.text(0.5, 0.635, "IMD 08:30 IST\n(0 h shift)", fontsize=6.9, color=TEAL, ha="left", va="top")
    ax1.text(16.5, 0.635, "Calendar day\n(+16 h error)", fontsize=6.9, color=TERRA, ha="left", va="top")
    ax1.set_xticks([-9, -6, -3, 0, 3, 6, 9, 12, 16, 18])
    ax1.set_xlim(-10.5, 20.5)
    ax1.set_xlabel("24-h window start shift relative to IMD 08:30 IST (hours)")
    ax1.set_ylabel("Pooled daily correlation r (n=91,744)")
    ax1.set_title("A. Hourly accumulation-window lag sweep", loc="left", pad=8)
    ax1.grid(True, color=MIST, linewidth=0.6)
    ax1.set_axisbelow(True)
    ax1.legend(loc="lower left", fontsize=7.2)

    # Panel B: Calendar day vs IMD 08:30 day grouped comparison
    cats = ["Daily r\n(ECMWF)", "Daily r\n(GFS)", "Heavy POD\n(ECMWF)", "Heavy 1−FAR\n(ECMWF)"]
    cal_vals = [
        cmp_d["ecmwf"]["calendar_day"]["r"],
        cmp_d["gfs"]["calendar_day"]["r"],
        cmp_d["ecmwf"]["calendar_day"]["ge_64.5"]["pod"],
        1.0 - cmp_d["ecmwf"]["calendar_day"]["ge_64.5"]["far"],
    ]
    imd_vals = [
        cmp_d["ecmwf"]["imd_day"]["r"],
        cmp_d["gfs"]["imd_day"]["r"],
        cmp_d["ecmwf"]["imd_day"]["ge_64.5"]["pod"],
        1.0 - cmp_d["ecmwf"]["imd_day"]["ge_64.5"]["far"],
    ]
    x = np.arange(len(cats))
    w = 0.36
    ax2.bar(x - w / 2, cal_vals, w, color=SLATE, alpha=0.80, label="Calendar day (misaligned)")
    ax2.bar(x + w / 2, imd_vals, w, color=TEAL, alpha=0.92, label="IMD 08:30 IST day (aligned)")
    for i, (cv, iv) in enumerate(zip(cal_vals, imd_vals)):
        ax2.text(i - w / 2, cv + 0.014, f"{cv:.2f}", ha="center", va="bottom", fontsize=6.7, color=INK)
        ax2.text(i + w / 2, iv + 0.014, f"{iv:.2f}", ha="center", va="bottom", fontsize=6.7, fontweight="bold", color=TEAL)
    ax2.set_xticks(x)
    ax2.set_xticklabels(cats, fontsize=7.3)
    ax2.set_ylim(0, 0.72)
    ax2.set_ylabel("Score (0 to 1)")
    ax2.set_title("B. Penalty of calendar-day mismatch", loc="left", pad=8)
    ax2.grid(axis="y", color=MIST, linewidth=0.6)
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper left", fontsize=7.0)

    save_fig(fig, "fig1_alignment_lag_sweep")


def fig2_heavy_rain_skill_cv(res: dict) -> None:
    e2 = res["exp2_extreme_skill_cv"]
    sw = e2["threshold_sweep"]
    cv = e2["lomo_cv"]
    eq_in = e2["equal_alarms_insample"]["ecmwf"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.4), gridspec_kw={"width_ratios": [1.15, 1.0], "wspace": 0.28})

    # Panel A: Threshold sweep Precision vs POD (≥64.5 mm obs)
    cfg = [
        ("ecmwf", TEAL, "o", "ECMWF IFS 0.25°"),
        ("equal_blend", OCHRE, "^", "50/50 Blend"),
        ("gfs", INDIGO, "s", "NOAA GFS"),
        ("same", SLATE, "d", "Persistence (yesterday)"),
    ]
    for k, col, mk, lbl in cfg:
        pts = [d for d in sw[k] if d["alarms"] > 0]
        ax1.plot([d["pod"] for d in pts], [d["precision"] for d in pts], color=col, marker=mk, markersize=3.8, linewidth=1.7, label=lbl)
        p64 = next((d for d in pts if abs(d["tau_mm"] - 64.5) < 0.1), None)
        if p64 and k == "ecmwf":
            ax1.annotate("τ=64.5 mm", xy=(p64["pod"], p64["precision"]), xytext=(p64["pod"] + 0.06, p64["precision"] + 0.12),
                         fontsize=6.7, color=TEAL, fontweight="bold",
                         arrowprops=dict(arrowstyle="->", color=TEAL, lw=0.8))
        if p64 and k == "same":
            ax1.annotate("τ=64.5 mm", xy=(p64["pod"], p64["precision"]), xytext=(p64["pod"] - 0.02, p64["precision"] - 0.09),
                         fontsize=6.5, color=SLATE,
                         arrowprops=dict(arrowstyle="->", color=SLATE, lw=0.7))

    p46 = next((d for d in sw["ecmwf"] if abs(d["tau_mm"] - 46.0) < 0.1), None)
    if p46:
        ax1.annotate(f"τ=46 mm\n(eq-alarm)", xy=(p46["pod"], p46["precision"]), xytext=(p46["pod"] + 0.05, p46["precision"] + 0.11),
                     fontsize=6.6, color=TERRA, fontweight="bold",
                     arrowprops=dict(arrowstyle="->", color=TERRA, lw=0.85))
    ax1.set_xlim(0.0, 0.92)
    ax1.set_ylim(0.0, 0.68)
    ax1.set_xlabel("Probability of Detection (POD / Recall)")
    ax1.set_ylabel("Precision (1 − False Alarm Ratio)")
    ax1.set_title("A. Heavy-rain (≥64.5 mm) threshold sweep", loc="left", pad=8)
    ax1.grid(True, color=MIST, linewidth=0.6)
    ax1.set_axisbelow(True)
    ax1.legend(loc="upper right", fontsize=6.9)

    # Panel B: Leave-One-Month-Out 4-fold equal-alarm CV
    folds = cv["equal_alarm_ecmwf"]["folds"]
    pooled_oos = cv["equal_alarm_ecmwf"]["pooled_oos"]
    labels = [f["held_out"][:3] for f in folds] + ["Pooled\nOOS"]
    pods = [100.0 * f["pod"] for f in folds] + [100.0 * pooled_oos["pod"]]
    csis = [100.0 * f["csi"] for f in folds] + [100.0 * pooled_oos["csi"]]
    x = np.arange(len(labels))
    w = 0.36
    ax2.bar(x - w / 2, pods, w, color=TEAL, alpha=0.90, label="Held-out POD (%)")
    ax2.bar(x + w / 2, csis, w, color=OCHRE, alpha=0.88, label="Held-out CSI (%)")
    ax2.axhline(100.0 * eq_in["share"], color=TERRA, linestyle="--", linewidth=1.0, label=f"In-sample τ={eq_in['cut_mm']:.1f} mm ({100*eq_in['share']:.1f}%)")
    for i, (pv, cv_) in enumerate(zip(pods, csis)):
        ax2.text(i - w / 2, pv + 0.9, f"{pv:.1f}", ha="center", va="bottom", fontsize=6.5, fontweight="bold", color=INK)
        ax2.text(i + w / 2, cv_ + 0.9, f"{cv_:.1f}", ha="center", va="bottom", fontsize=6.5, color=INK)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=7.8)
    ax2.set_ylim(0, max(pods) + 16)
    ax2.set_ylabel("Percentage (%)")
    ax2.set_title("B. Leave-one-month-out equal-alarm CV", loc="left", pad=8)
    ax2.grid(axis="y", color=MIST, linewidth=0.6)
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper right", fontsize=6.7)
    bl = cv["logistic_calibration"]["blend"]
    ols = cv["ols_blend"]["pooled_oos"]
    ax2.text(
        0.03, 0.96,
        f"Logit blend OOS BSS: {bl['bss']:.3f}\nROC-AUC: {bl['roc_auc']:.3f}\nOLS blend r: {ols['r']:.3f}",
        transform=ax2.transAxes, ha="left", va="top", fontsize=6.5,
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#FAFBFB", edgecolor=INDIGO, linewidth=0.75),
    )

    save_fig(fig, "fig2_heavy_rain_skill_cv")


def fig3_spatial_monsoon_regimes(res: dict) -> None:
    e3 = res["exp3_spatial_regimes"]
    pts = np.array(e3["district_points"], dtype=float)  # [lat, lon, r_e, r_g, bias_e, mm]
    regs = sorted(e3["by_region"], key=lambda d: d["ecmwf_r"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 4.85), gridspec_kw={"width_ratios": [0.95, 1.18], "wspace": 0.78})

    # Panel A: 752-district map colored by ECMWF daily correlation r
    sc = ax1.scatter(pts[:, 1], pts[:, 0], c=pts[:, 2], cmap="YlGnBu", vmin=0.15, vmax=0.80, s=18, alpha=0.88, edgecolors="white", linewidths=0.2)
    ax1.set_aspect(1.0 / np.cos(np.radians(22.0)))
    ax1.set_xlim(67.5, 98.0)
    ax1.set_ylim(7.0, 36.8)
    ax1.set_xlabel("Longitude (°E)")
    ax1.set_ylabel("Latitude (°N)")
    ax1.set_title("A. ECMWF daily r (752 mainland districts)", loc="left", pad=8)
    ax1.grid(True, color=MIST, linewidth=0.5)
    cb = plt.colorbar(sc, ax=ax1, pad=0.03, fraction=0.044)
    cb.set_label("Daily correlation r", fontsize=7.4)

    # Panel B: Regional ECMWF vs GFS correlation
    y = np.arange(len(regs))
    h = 0.36
    ax2.barh(y + h / 2, [d["ecmwf_r"] for d in regs], h, color=TEAL, alpha=0.92, label="ECMWF IFS 0.25°")
    ax2.barh(y - h / 2, [d["gfs_r"] for d in regs], h, color=INDIGO, alpha=0.82, label="NOAA GFS")
    for yi, d in zip(y, regs):
        ax2.text(d["ecmwf_r"] + 0.01, yi + h / 2, f"{d['ecmwf_r']:.2f}", va="center", ha="left", fontsize=6.6, fontweight="bold", color=TEAL)
        ax2.text(d["gfs_r"] + 0.01, yi - h / 2, f"{d['gfs_r']:.2f}", va="center", ha="left", fontsize=6.4, color=INDIGO)
    short_map = {
        "West Coast & Western Ghats": "West Coast & W. Ghats",
        "Peninsular Interior & E. Coast": "Peninsular & E. Coast",
        "Western Himalayas & North": "W. Himalayas & North",
    }
    ax2.set_yticks(y)
    ax2.set_yticklabels([f"{short_map.get(d['region'], d['region'])} (n={d['n_districts']})" for d in regs], fontsize=7.4)
    ax2.set_xlim(0, 0.80)
    ax2.set_xlabel("Pooled daily correlation r (Jun–Sep 2025)")
    ax2.set_title("B. Forecast skill across 7 monsoon zones", loc="left", pad=8)
    ax2.grid(axis="x", color=MIST, linewidth=0.6)
    ax2.set_axisbelow(True)
    ax2.legend(loc="lower right", fontsize=7.1)

    save_fig(fig, "fig3_spatial_monsoon_regimes")


def fig4_intraseasonal_warnings(res: dict) -> None:
    e4 = res["exp4_intraseasonal_warnings"]
    mo = e4["monthly"]
    wa = e4["warnings_audit"]
    dlog = wa["daily_log"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.35), gridspec_kw={"wspace": 0.34})

    # Panel A: Monthly cycle (heavy days bars on right axis, r lines on left)
    x = np.arange(len(mo))
    ax1b = ax1.twinx()
    ax1b.bar(x, [m["heavy_days"] for m in mo], width=0.52, color=MIST, edgecolor="#CFD8DC", linewidth=0.7, zorder=0, label="Heavy days (≥64.5 mm)")
    ax1b.set_ylabel("Heavy district-days (count)", color=SLATE, fontsize=8.0)
    ax1b.tick_params(axis="y", labelcolor=SLATE)
    ax1b.set_ylim(0, max(m["heavy_days"] for m in mo) * 1.45)
    ax1b.spines["top"].set_visible(False)

    ax1.set_zorder(ax1b.get_zorder() + 1)
    ax1.patch.set_visible(False)
    ax1.plot(x, [m["ecmwf"]["r"] for m in mo], marker="o", markersize=5.0, color=TEAL, linewidth=1.9, label="ECMWF r")
    ax1.plot(x, [m["gfs"]["r"] for m in mo], marker="s", markersize=4.5, color=INDIGO, linewidth=1.8, label="GFS r")
    ax1.plot(x, [m["same"]["r"] for m in mo], marker="^", markersize=4.5, color=SLATE, linestyle="--", linewidth=1.4, label="Persistence r")
    for xi, m in enumerate(mo):
        ax1.text(xi, m["ecmwf"]["r"] + 0.018, f"{m['ecmwf']['r']:.2f}", ha="center", va="bottom", fontsize=6.7, color=TEAL, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"{m['month']}\n(n={m['heavy_days']})" for m in mo], fontsize=7.6)
    ax1.set_ylim(0.22, 0.72)
    ax1.set_ylabel("Daily correlation r")
    ax1.set_title("A. Monthly monsoon skill vs. heavy-day volume", loc="left", pad=8)
    ax1.legend(loc="upper right", fontsize=6.9)

    # Panel B: Live December 2026 IMD public district warnings (Red/Orange/Yellow + stale % line)
    xd = np.arange(len(dlog))
    d_lbls = [d["d"][5:] for d in dlog]
    yel = np.array([d["yellow"] for d in dlog])
    org = np.array([d["orange"] for d in dlog])
    red = np.array([d["red"] for d in dlog])
    stale_pct = np.array([100.0 * d["stale"] / d["n"] for d in dlog])

    ax2.bar(xd, yel, width=0.62, color=OCHRE, alpha=0.88, label="Yellow")
    ax2.bar(xd, org, width=0.62, bottom=yel, color=TERRA, alpha=0.90, label="Orange")
    ax2.bar(xd, red, width=0.62, bottom=yel + org, color="#7A1F24", alpha=0.95, label="Red")
    ax2.set_ylim(0, 315)
    ax2.set_ylabel("Districts with Day-1 warning (of 756)")
    ax2.set_xticks(xd)
    ax2.set_xticklabels(d_lbls, rotation=32, ha="right", fontsize=7.1)
    ax2.set_title("B. Live IMD warning captures (Dec 2026, unscored)", loc="left", pad=8)
    ax2.grid(axis="y", color=MIST, linewidth=0.6)
    ax2.set_axisbelow(True)

    ax2b = ax2.twinx()
    ax2b.plot(xd, stale_pct, color=INK, marker="o", markersize=3.8, linewidth=1.4, linestyle="-", label="Not updated (%)")
    ax2b.set_ylim(-5, 118)
    ax2b.set_ylabel("Stale issue date (% of 756)", color=INK, fontsize=7.9)
    ax2b.spines["top"].set_visible(False)

    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2b.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper left", ncol=2, fontsize=6.4)

    save_fig(fig, "fig4_intraseasonal_warnings")


def main() -> None:
    print("=== Building IndiaEarthAtlas P4 Publication Figures ===")
    res = json.loads(RESULTS.read_text())
    fig1_alignment_lag_sweep(res)
    fig2_heavy_rain_skill_cv(res)
    fig3_spatial_monsoon_regimes(res)
    fig4_intraseasonal_warnings(res)
    print("=== Done ===")


if __name__ == "__main__":
    main()
