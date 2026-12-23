#!/usr/bin/env python3
"""Run 4 reproducible experiments for IndiaEarthAtlas P4 (Monsoon 2025 08:30 IST–aligned).

Outputs:
  main/projects/P4_forecast_record/paper/results/study_results.json

Strictly read-only on all project databases and raw files; zero edits to old
calendar-day files, zero emails, deterministic seed 20261222.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import re
import sqlite3
import time
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score

P4 = Path(__file__).resolve().parents[1]
REC = P4 / "data" / "records"
LEDGER_P = P4 / "web" / "data" / "ledger.json"
PAPER = Path(__file__).resolve().parent
RESULTS_DIR = PAPER / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

SEED = 20261222
START = dt.date(2025, 6, 1)
DAYS_ALL = 122  # 2025-06-01 to 2025-09-30
THRESHOLDS = (2.5, 15.6, 64.5)
SWEEP_TAU = (5, 10, 15, 20, 25, 30, 35, 40, 45, 46, 50, 55, 60, 64.5, 70, 80)
LAG_OFFSETS_H = (-30, -27, -24, -21, -18, -15, -12, -9, -6, -5, -3, 0, 3, 6)
MONTH_SLICES = (
    ("June", 0, 29),       # 2025-06-02 .. 2025-06-30 (29 days)
    ("July", 29, 60),      # 2025-07-01 .. 2025-07-31 (31 days)
    ("August", 60, 91),    # 2025-08-01 .. 2025-08-31 (31 days)
    ("September", 91, 121),# 2025-09-01 .. 2025-09-30 (30 days)
)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def wilson_ci(k: int, n: int, z: float = 1.95996) -> dict[str, float]:
    if n <= 0:
        return {"rate": 0.0, "lo": 0.0, "hi": 0.0}
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n) / denom
    return {
        "rate": round(100.0 * p, 2),
        "lo": round(100.0 * max(0.0, center - half), 2),
        "hi": round(100.0 * min(1.0, center + half), 2),
    }


def window_sum(arr: np.ndarray, t0: dt.datetime, start_utc: dt.datetime) -> float | None:
    i = int((start_utc - t0).total_seconds() // 3600)
    if i < 0 or i + 25 > len(arr):
        return None
    seg = arr[i + 1 : i + 25]
    if np.isnan(seg).any():
        return None
    return float(np.sum(seg))


def cont_scores(o: np.ndarray, p: np.ndarray) -> dict[str, float]:
    n = len(o)
    mo = float(np.mean(o))
    mp = float(np.mean(p))
    do = o - mo
    dp = p - mp
    denom = math.sqrt(float(np.sum(do * do) * np.sum(dp * dp)))
    r = float(np.sum(do * dp) / denom) if denom > 0 else 0.0
    mae = float(np.mean(np.abs(o - p)))
    bias_pct = 100.0 * (mp / mo - 1.0) if mo > 0 else 0.0
    return {"n": int(n), "r": round(r, 4), "mae": round(mae, 3), "bias_pct": round(bias_pct, 2)}


def cat_scores(o: np.ndarray, p: np.ndarray, thr_obs: float, thr_fc: float | None = None) -> dict[str, float | int]:
    tf = thr_obs if thr_fc is None else thr_fc
    oy = o >= thr_obs
    py = p >= tf
    h = int(np.sum(oy & py))
    m = int(np.sum(oy & ~py))
    f = int(np.sum(~oy & py))
    c = int(np.sum(~oy & ~py))
    n = h + m + f + c
    pod = h / (h + m) if (h + m) > 0 else 0.0
    far = f / (h + f) if (h + f) > 0 else 0.0
    pofd = f / (f + c) if (f + c) > 0 else 0.0
    csi = h / (h + m + f) if (h + m + f) > 0 else 0.0
    pss = pod - pofd  # Peirce Skill Score / Hanssen-Kuipers
    h_rand = ((h + m) * (h + f)) / n if n > 0 else 0.0
    ets_den = (h + m + f - h_rand)
    ets = (h - h_rand) / ets_den if ets_den > 0 else 0.0
    return {
        "h": h, "m": m, "f": f, "c": c,
        "pod": round(pod, 4),
        "far": round(far, 4),
        "csi": round(csi, 4),
        "pss": round(pss, 4),
        "ets": round(ets, 4),
    }


def region_of(lat: float, lon: float) -> str:
    if lon >= 88.0:
        return "Northeast & E. Himalayas"
    if lat >= 29.5:
        return "Western Himalayas & North"
    if 20.5 <= lat < 29.5 and lon < 76.5:
        return "Northwest & Gujarat"
    if 24.5 <= lat < 29.5 and 76.5 <= lon < 88.0:
        return "Indo-Gangetic Plains"
    if 18.5 <= lat < 24.5 and 76.5 <= lon < 88.0:
        return "Central Monsoon Core"
    if lat < 20.5 and lon <= 76.2:
        return "West Coast & Western Ghats"
    return "Peninsular Interior & E. Coast"


def km_dist(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p, q = math.radians(lat1), math.radians(lat2)
    x = math.sin((q - p) / 2.0) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(lon2 - lon1) / 2.0) ** 2
    return 12742.0 * math.asin(math.sqrt(min(1.0, x)))


def load_data() -> dict:
    db_p = REC / "p4_forecast.sqlite"
    hourly_p = REC / "aligned_sample_hourly.jsonl"
    con = sqlite3.connect(f"file:{db_p}?mode=ro", uri=True)
    meta = {}
    grid_cells = {}
    for row in con.execute(
        "SELECT obj_id, district, lat, lon, imd_grid_lat, imd_grid_lon, imd_daily_json "
        "FROM monsoon2025_district_backtest WHERE grid_status='mainland_025_cell'"
    ):
        oid, name, lat, lon, gla, glo, ojson = row
        meta[oid] = (name, float(lat), float(lon), float(gla), float(glo), np.array(json.loads(ojson), dtype=np.float64))
        grid_cells.setdefault((float(gla), float(glo)), 0)
        grid_cells[(float(gla), float(glo))] += 1

    rows = []
    with hourly_p.open() as f:
        for line in f:
            w = json.loads(line)
            oid = w["obj_id"]
            if oid not in meta:
                continue
            t0 = dt.datetime.fromisoformat(w["t0"])
            ec = np.array([np.nan if v is None else float(v) for v in w["ecmwf_ifs025"]], dtype=np.float64)
            gf = np.array([np.nan if v is None else float(v) for v in w["gfs_seamless"]], dtype=np.float64)
            rows.append((oid, t0, ec, gf))
    rows.sort(key=lambda x: x[0])
    assert len(rows) == 752, f"Expected 752 mainland districts, got {len(rows)}"

    # Pre-extract 122-day matrix (June 1..Sep 30) for IMD day (-21h) and calendar day (-5h)
    n_d = len(rows)
    obs_all = np.zeros((n_d, DAYS_ALL), dtype=np.float64)
    ec_imd = np.zeros((n_d, DAYS_ALL), dtype=np.float64)
    gf_imd = np.zeros((n_d, DAYS_ALL), dtype=np.float64)
    ec_cal = np.zeros((n_d, DAYS_ALL), dtype=np.float64)
    gf_cal = np.zeros((n_d, DAYS_ALL), dtype=np.float64)
    lats = np.zeros(n_d, dtype=np.float64)
    lons = np.zeros(n_d, dtype=np.float64)
    names = []
    oids = []

    # Check lag-sweep indices valid for all 752 districts & all 122 days
    for idx, (oid, t0, ec, gf) in enumerate(rows):
        name, lat, lon, _, _, obs = meta[oid]
        obs_all[idx] = obs
        lats[idx] = lat
        lons[idx] = lon
        names.append(name)
        oids.append(oid)
        for d in range(DAYS_ALL):
            day0 = dt.datetime.combine(START + dt.timedelta(days=d), dt.time())
            e_i = window_sum(ec, t0, day0 - dt.timedelta(hours=21))
            g_i = window_sum(gf, t0, day0 - dt.timedelta(hours=21))
            e_c = window_sum(ec, t0, day0 - dt.timedelta(hours=5))
            g_c = window_sum(gf, t0, day0 - dt.timedelta(hours=5))
            assert None not in (e_i, g_i, e_c, g_c), f"Missing value at {oid} day {d}"
            ec_imd[idx, d] = e_i
            gf_imd[idx, d] = g_i
            ec_cal[idx, d] = e_c
            gf_cal[idx, d] = g_c

    return {
        "con": con,
        "rows": rows,
        "meta": meta,
        "grid_cells": grid_cells,
        "oids": oids,
        "names": names,
        "lats": lats,
        "lons": lons,
        "obs_all": obs_all,
        "ec_imd": ec_imd,
        "gf_imd": gf_imd,
        "ec_cal": ec_cal,
        "gf_cal": gf_cal,
    }


def run_exp1(dat: dict) -> dict:
    obs = dat["obs_all"]
    o_flat = obs.ravel()
    ec_i, gf_i = dat["ec_imd"].ravel(), dat["gf_imd"].ravel()
    ec_c, gf_c = dat["ec_cal"].ravel(), dat["gf_cal"].ravel()

    # Exact parity vs aligned_sample_scores.json
    pairs_summary = {}
    for m, fc_c, fc_i in (("ecmwf", ec_c, ec_i), ("gfs", gf_c, gf_i)):
        pairs_summary[m] = {
            "calendar_day": {**cont_scores(o_flat, fc_c), **{f"ge_{t}": cat_scores(o_flat, fc_c, t) for t in THRESHOLDS}},
            "imd_day": {**cont_scores(o_flat, fc_i), **{f"ge_{t}": cat_scores(o_flat, fc_i, t) for t in THRESHOLDS}},
        }

    # Per-district Δr = r_IMD - r_cal
    per_dist = {}
    for m, m_c, m_i in (("ecmwf", dat["ec_cal"], dat["ec_imd"]), ("gfs", dat["gf_cal"], dat["gf_imd"])):
        dr = []
        for i in range(len(dat["rows"])):
            rc = cont_scores(obs[i], m_c[i])["r"]
            ri = cont_scores(obs[i], m_i[i])["r"]
            dr.append(ri - rc)
        arr = np.array(dr)
        per_dist[m] = {
            "median_delta_r": round(float(np.median(arr)), 4),
            "mean_delta_r": round(float(np.mean(arr)), 4),
            "q25_delta_r": round(float(np.percentile(arr, 25)), 4),
            "q75_delta_r": round(float(np.percentile(arr, 75)), 4),
            "share_improved_pct": round(100.0 * float(np.mean(arr > 0)), 2),
            "n_improved": int(np.sum(arr > 0)),
        }

    # Hourly window-start lag sweep across all 752 districts & all 122 days
    lag_sweep = {"ecmwf": [], "gfs": []}
    for off_h in LAG_OFFSETS_H:
        e_mat = np.zeros_like(obs)
        g_mat = np.zeros_like(obs)
        valid = True
        for idx, (oid, t0, ec, gf) in enumerate(dat["rows"]):
            for d in range(DAYS_ALL):
                start_utc = dt.datetime.combine(START + dt.timedelta(days=d), dt.time()) + dt.timedelta(hours=off_h)
                ev = window_sum(ec, t0, start_utc)
                gv = window_sum(gf, t0, start_utc)
                if ev is None or gv is None:
                    valid = False
                    break
                e_mat[idx, d] = ev
                g_mat[idx, d] = gv
            if not valid:
                break
        if not valid:
            continue
        for m, mat in (("ecmwf", e_mat), ("gfs", g_mat)):
            pf = mat.ravel()
            cs = cont_scores(o_flat, pf)
            hs = cat_scores(o_flat, pf, 64.5)
            lag_sweep[m].append({
                "offset_h_from_00utc_d": off_h,
                "shift_from_imd_h": off_h - (-21),
                "r": cs["r"],
                "mae": cs["mae"],
                "heavy_pod": hs["pod"],
                "heavy_far": hs["far"],
                "heavy_csi": hs["csi"],
            })

    return {
        "n_districts": len(dat["rows"]),
        "n_days": DAYS_ALL,
        "n_pairs": int(obs.size),
        "alignment_comparison": pairs_summary,
        "per_district_delta_r": per_dist,
        "lag_sweep": lag_sweep,
    }


def run_exp2(dat: dict, ledger: dict) -> dict:
    # Exact 752 x 121 panel (June 2 .. Sep 30) matching ledger.json
    obs = dat["obs_all"][:, 1:]          # (752, 121)
    same = dat["obs_all"][:, :-1]        # yesterday
    ec = dat["ec_imd"][:, 1:]
    gf = dat["gf_imd"][:, 1:]
    bl = 0.5 * (ec + gf)
    models = {"ecmwf": ec, "gfs": gf, "equal_blend": bl, "same": same}

    o_flat = obs.ravel()
    y_heavy = (o_flat >= 64.5).astype(np.int64)
    seen = int(np.sum(y_heavy))
    nd = obs.shape[1]

    # 7-day week-block bootstrap CIs (B=1000, seed=20261222)
    rng = np.random.default_rng(SEED)
    block_edges = [(a, min(a + 7, nd)) for a in range(0, nd, 7)]
    nb = len(block_edges)
    # Precompute additive stats per block for fast vectorized bootstrap
    block_sums = {}
    for m, mat in models.items():
        arr = np.zeros((nb, 9), dtype=np.float64)  # n, o, p, oo, pp, op, h, m, f
        for bi, (a, b) in enumerate(block_edges):
            oo = obs[:, a:b].ravel()
            pp = mat[:, a:b].ravel()
            oy = oo >= 64.5
            py = pp >= 64.5
            arr[bi] = [
                len(oo),
                np.sum(oo), np.sum(pp),
                np.sum(oo * oo), np.sum(pp * pp), np.sum(oo * pp),
                np.sum(oy & py), np.sum(oy & ~py), np.sum(~oy & py),
            ]
        block_sums[m] = arr

    boot_idx = rng.integers(0, nb, size=(1000, nb))
    pooled = {}
    for m, mat in models.items():
        pf = mat.ravel()
        cs = cont_scores(o_flat, pf)
        cats = {f"ge_{t}": cat_scores(o_flat, pf, t) for t in THRESHOLDS}
        bs = block_sums[m][boot_idx].sum(axis=1)  # (1000, 9)
        n_, o_, p_, oo_, pp_, op_, h_, m_, f_ = [bs[:, k] for k in range(9)]
        r_b = (op_ - o_ * p_ / n_) / np.sqrt(np.maximum((oo_ - o_ * o_ / n_) * (pp_ - p_ * p_ / n_), 1e-12))
        pod_b = h_ / np.maximum(h_ + m_, 1.0)
        far_b = f_ / np.maximum(h_ + f_, 1.0)
        csi_b = h_ / np.maximum(h_ + m_ + f_, 1.0)
        pooled[m] = {
            **cs,
            **cats,
            "roc_auc_heavy": round(float(roc_auc_score(y_heavy, pf)), 4),
            "pr_auc_heavy": round(float(average_precision_score(y_heavy, pf)), 4),
            "ci95": {
                "r": [round(float(np.percentile(r_b, 2.5)), 4), round(float(np.percentile(r_b, 97.5)), 4)],
                "heavy_pod": [round(float(np.percentile(pod_b, 2.5)), 4), round(float(np.percentile(pod_b, 97.5)), 4)],
                "heavy_far": [round(float(np.percentile(far_b, 2.5)), 4), round(float(np.percentile(far_b, 97.5)), 4)],
                "heavy_csi": [round(float(np.percentile(csi_b, 2.5)), 4), round(float(np.percentile(csi_b, 97.5)), 4)],
            },
        }

    # Threshold sweep
    sweep = {}
    for m, mat in models.items():
        pf = mat.ravel()
        rows_s = []
        for tau in SWEEP_TAU:
            sc = cat_scores(o_flat, pf, 64.5, float(tau))
            rows_s.append({
                "tau_mm": float(tau),
                "alarms": sc["h"] + sc["f"],
                "pod": sc["pod"],
                "precision": round(1.0 - sc["far"], 4) if (sc["h"] + sc["f"]) > 0 else 0.0,
                "far": sc["far"],
                "csi": sc["csi"],
                "ets": sc["ets"],
            })
        sweep[m] = rows_s

    # Leave-One-Month-Out 4-fold Temporal Cross-Validation
    month_idx = np.zeros(nd, dtype=np.int64)
    for mi, (_, a, b) in enumerate(MONTH_SLICES):
        month_idx[a:b] = mi

    cv_eq_folds = []
    tot_eq = {"h": 0, "m": 0, "f": 0, "c": 0}
    prob_oof = {"ecmwf": np.zeros((752, nd)), "gfs": np.zeros((752, nd)), "blend": np.zeros((752, nd))}
    blend_oof = np.zeros((752, nd))
    blend_weights = []

    for mi, (mname, a, b) in enumerate(MONTH_SLICES):
        tr_cols = month_idx != mi
        te_cols = month_idx == mi
        o_tr = obs[:, tr_cols].ravel()
        o_te = obs[:, te_cols].ravel()
        y_tr = (o_tr >= 64.5).astype(np.int64)
        e_tr, e_te = ec[:, tr_cols].ravel(), ec[:, te_cols].ravel()
        g_tr, g_te = gf[:, tr_cols].ravel(), gf[:, te_cols].ravel()

        # 1) Equal-alarm frequency-matched threshold fit strictly on 3 training months
        k_tr = int(np.sum(y_tr))
        cut_mm = float(np.sort(e_tr)[-k_tr])
        sc_te = cat_scores(o_te, e_te, 64.5, cut_mm)
        for k in ("h", "m", "f", "c"):
            tot_eq[k] += sc_te[k]
        cv_eq_folds.append({
            "held_out": mname,
            "train_cut_mm": round(cut_mm, 2),
            "observed_heavy": sc_te["h"] + sc_te["m"],
            "alarms": sc_te["h"] + sc_te["f"],
            "pod": sc_te["pod"],
            "far": sc_te["far"],
            "csi": sc_te["csi"],
            "ets": sc_te["ets"],
        })

        # 2) Logistic calibration on log1p(rain)
        for key, Xtr, Xte in (
            ("ecmwf", np.log1p(e_tr)[:, None], np.log1p(e_te)[:, None]),
            ("gfs", np.log1p(g_tr)[:, None], np.log1p(g_te)[:, None]),
            ("blend", np.column_stack([np.log1p(e_tr), np.log1p(g_tr)]), np.column_stack([np.log1p(e_te), np.log1p(g_te)])),
        ):
            clf = LogisticRegression(C=10.0, max_iter=500)
            clf.fit(Xtr, y_tr)
            prob_oof[key][:, te_cols] = clf.predict_proba(Xte)[:, 1].reshape(752, -1)

        # 3) OLS optimal continuous blend (with intercept)
        Xtr_c = np.column_stack([np.ones_like(e_tr), e_tr, g_tr])
        beta, _, _, _ = np.linalg.lstsq(Xtr_c, o_tr, rcond=None)
        blend_weights.append({"held_out": mname, "intercept": round(float(beta[0]), 3), "w_ecmwf": round(float(beta[1]), 3), "w_gfs": round(float(beta[2]), 3)})
        pred_te = np.maximum(0.0, beta[0] + beta[1] * e_te + beta[2] * g_te)
        blend_oof[:, te_cols] = pred_te.reshape(752, -1)

    p_clim = float(np.mean(y_heavy))
    brier_clim = float(np.mean((y_heavy - p_clim) ** 2))
    cv_logit = {}
    for key in ("ecmwf", "gfs", "blend"):
        pr = prob_oof[key].ravel()
        brier = float(np.mean((pr - y_heavy) ** 2))
        bss = 1.0 - brier / brier_clim
        cv_logit[key] = {
            "brier": round(brier, 5),
            "brier_clim": round(brier_clim, 5),
            "bss": round(bss, 4),
            "roc_auc": round(float(roc_auc_score(y_heavy, pr)), 4),
            "pr_auc": round(float(average_precision_score(y_heavy, pr)), 4),
        }

    eq_h, eq_m, eq_f, eq_c = tot_eq["h"], tot_eq["m"], tot_eq["f"], tot_eq["c"]
    eq_n = eq_h + eq_m + eq_f + eq_c
    eq_pod = eq_h / (eq_h + eq_m)
    eq_far = eq_f / (eq_h + eq_f)
    eq_csi = eq_h / (eq_h + eq_m + eq_f)
    eq_hrand = ((eq_h + eq_m) * (eq_h + eq_f)) / eq_n
    eq_ets = (eq_h - eq_hrand) / (eq_h + eq_m + eq_f - eq_hrand)

    return {
        "panel": {"districts": 752, "days": nd, "pairs": int(obs.size), "heavy_days_ge_64_5": seen, "base_rate_pct": round(100.0 * p_clim, 3)},
        "pooled": pooled,
        "error_anatomy": ledger["heavy_errors"],
        "equal_alarms_insample": ledger["equal_alarms"],
        "threshold_sweep": sweep,
        "lomo_cv": {
            "equal_alarm_ecmwf": {
                "folds": cv_eq_folds,
                "pooled_oos": {
                    "h": eq_h, "m": eq_m, "f": eq_f,
                    "alarms": eq_h + eq_f,
                    "pod": round(eq_pod, 4),
                    "far": round(eq_far, 4),
                    "csi": round(eq_csi, 4),
                    "ets": round(eq_ets, 4),
                },
            },
            "logistic_calibration": cv_logit,
            "ols_blend": {
                "folds": blend_weights,
                "pooled_oos": cont_scores(o_flat, blend_oof.ravel()),
            },
        },
    }


def run_exp3(dat: dict) -> dict:
    obs = dat["obs_all"][:, 1:]
    ec = dat["ec_imd"][:, 1:]
    gf = dat["gf_imd"][:, 1:]
    lats, lons = dat["lats"], dat["lons"]

    regions = [region_of(float(la), float(lo)) for la, lo in zip(lats, lons)]
    reg_order = [
        "West Coast & Western Ghats",
        "Central Monsoon Core",
        "Northwest & Gujarat",
        "Indo-Gangetic Plains",
        "Northeast & E. Himalayas",
        "Western Himalayas & North",
        "Peninsular Interior & E. Coast",
    ]
    by_region = []
    tot_n = 0
    for rn in reg_order:
        idx = [i for i, r in enumerate(regions) if r == rn]
        tot_n += len(idx)
        o_r = obs[idx].ravel()
        e_r = ec[idx].ravel()
        g_r = gf[idx].ravel()
        ce = cont_scores(o_r, e_r)
        cg = cont_scores(o_r, g_r)
        he = cat_scores(o_r, e_r, 64.5)
        hg = cat_scores(o_r, g_r, 64.5)
        by_region.append({
            "region": rn,
            "n_districts": len(idx),
            "mean_season_mm": round(float(np.mean(np.sum(obs[idx], axis=1))), 1),
            "heavy_days": he["h"] + he["m"],
            "ecmwf_r": ce["r"],
            "ecmwf_mae": ce["mae"],
            "ecmwf_bias_pct": ce["bias_pct"],
            "ecmwf_heavy_pod": he["pod"],
            "ecmwf_heavy_far": he["far"],
            "gfs_r": cg["r"],
            "gfs_mae": cg["mae"],
            "gfs_bias_pct": cg["bias_pct"],
            "gfs_heavy_pod": hg["pod"],
            "gfs_heavy_far": hg["far"],
            "delta_r_e_minus_g": round(ce["r"] - cg["r"], 4),
        })
    assert tot_n == 752, f"Regional partition sum {tot_n} != 752"

    # Seasonal rainfall quartiles
    season_mm = np.sum(obs, axis=1)
    order = np.argsort(season_mm)
    by_quartile = []
    for qi, qname in enumerate(("Q1 (driest)", "Q2", "Q3", "Q4 (wettest)")):
        idx = order[qi * 188 : (qi + 1) * 188]
        o_q = obs[idx].ravel()
        e_q = ec[idx].ravel()
        g_q = gf[idx].ravel()
        ce = cont_scores(o_q, e_q)
        cg = cont_scores(o_q, g_q)
        he = cat_scores(o_q, e_q, 64.5)
        hg = cat_scores(o_q, g_q, 64.5)
        by_quartile.append({
            "quartile": qname,
            "n_districts": len(idx),
            "min_mm": round(float(np.min(season_mm[idx])), 1),
            "max_mm": round(float(np.max(season_mm[idx])), 1),
            "heavy_days": he["h"] + he["m"],
            "ecmwf_r": ce["r"],
            "ecmwf_mae": ce["mae"],
            "ecmwf_bias_pct": ce["bias_pct"],
            "ecmwf_heavy_pod": he["pod"],
            "ecmwf_heavy_far": he["far"],
            "gfs_r": cg["r"],
            "gfs_bias_pct": cg["bias_pct"],
            "gfs_heavy_pod": hg["pod"],
        })

    # Compact district points for map plotting: [lat, lon, r_e, r_g, bias_e_pct, season_mm]
    pts = []
    for i in range(752):
        ce = cont_scores(obs[i], ec[i])
        cg = cont_scores(obs[i], gf[i])
        pts.append([
            round(float(lats[i]), 2),
            round(float(lons[i]), 2),
            round(ce["r"], 3),
            round(cg["r"], 3),
            round(ce["bias_pct"], 1),
            int(round(float(season_mm[i]))),
        ])

    shared = sum(1 for v in dat["grid_cells"].values() if v > 1)
    return {
        "n_districts": 752,
        "unique_imd_025_cells": len(dat["grid_cells"]),
        "shared_grid_cells": shared,
        "by_region": by_region,
        "by_rainfall_quartile": by_quartile,
        "district_points_fmt": "[lat, lon, ecmwf_r, gfs_r, ecmwf_bias_pct, season_mm]",
        "district_points": pts,
    }


def run_exp4(dat: dict, ledger: dict) -> dict:
    obs = dat["obs_all"][:, 1:]
    same = dat["obs_all"][:, :-1]
    ec = dat["ec_imd"][:, 1:]
    gf = dat["gf_imd"][:, 1:]

    monthly = []
    for mname, a, b in MONTH_SLICES:
        o_m = obs[:, a:b].ravel()
        row = {"month": mname, "days": b - a, "heavy_days": int(np.sum(o_m >= 64.5))}
        for s, mat in (("ecmwf", ec), ("gfs", gf), ("same", same)):
            p_m = mat[:, a:b].ravel()
            cs = cont_scores(o_m, p_m)
            hs = cat_scores(o_m, p_m, 64.5)
            row[s] = {
                "r": cs["r"],
                "mae": cs["mae"],
                "bias_pct": cs["bias_pct"],
                "pod": hs["pod"],
                "far": hs["far"],
                "csi": hs["csi"],
            }
        monthly.append(row)

    w = ledger["warnings"]
    stale_pcts = [100.0 * d["stale"] / d["n"] for d in w["log"]]
    lead_ci = []
    for l in w["lead"]:
        lead_ci.append({
            **l,
            "kept_ci": wilson_ci(l["kept"], l["early"]),
            "foreseen_ci": wilson_ci(l["foreseen"], l["on_day"]),
        })
    return {
        "monthly": monthly,
        "warnings_audit": {
            "n_capture_days": len(w["log"]),
            "first_date": w["log"][0]["d"],
            "last_date": w["log"][-1]["d"],
            "stale_pct_min": round(min(stale_pcts), 1),
            "stale_pct_median": round(float(np.median(stale_pcts)), 1),
            "stale_pct_max": round(max(stale_pcts), 1),
            "daily_log": w["log"],
            "lead_consistency": lead_ci,
        },
    }


def main() -> None:
    t0 = time.time()
    print("=== Running IndiaEarthAtlas P4 Study Experiments (seed=20261222) ===")
    ledger = json.loads(LEDGER_P.read_text())
    dat = load_data()
    print(f"  Loaded {len(dat['rows'])} districts × {DAYS_ALL} days from read-only SQLite + hourly JSONL")

    print("  [1/4] Alignment audit & hourly lag sweep (-30h .. +6h)...")
    e1 = run_exp1(dat)
    ae = e1["alignment_comparison"]["ecmwf"]
    ag = e1["alignment_comparison"]["gfs"]
    print(f"        ECMWF r: {ae['calendar_day']['r']} -> {ae['imd_day']['r']} | GFS r: {ag['calendar_day']['r']} -> {ag['imd_day']['r']} | {e1['per_district_delta_r']['ecmwf']['share_improved_pct']}% dist improved")

    print("  [2/4] Extreme-rain skill, error anatomy, & LOMO 4-fold temporal CV...")
    e2 = run_exp2(dat, ledger)
    cv = e2["lomo_cv"]
    print(f"        OOS eq-alarm POD={cv['equal_alarm_ecmwf']['pooled_oos']['pod']} (vs in-sample {e2['equal_alarms_insample']['ecmwf']['share']:.4f}) | Blend BSS={cv['logistic_calibration']['blend']['bss']} | OLS blend r={cv['ols_blend']['pooled_oos']['r']}")

    print("  [3/4] Spatial monsoon regimes (7 zones) & rainfall quartiles...")
    e3 = run_exp3(dat)
    print(f"        {e3['unique_imd_025_cells']} unique IMD 0.25° cells ({e3['shared_grid_cells']} shared)")

    print("  [4/4] Intraseasonal monthly cycle & live IMD warnings audit...")
    e4 = run_exp4(dat, ledger)
    wa = e4["warnings_audit"]
    print(f"        {wa['n_capture_days']} live warning days ({wa['first_date']}..{wa['last_date']}), median stale={wa['stale_pct_median']}%")

    out = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "seed": SEED,
        "runtime_sec": round(time.time() - t0, 2),
        "inputs_sha256": {
            "p4_forecast_sqlite": sha256_file(REC / "p4_forecast.sqlite"),
            "aligned_sample_hourly_jsonl": sha256_file(REC / "aligned_sample_hourly.jsonl"),
            "capture_days_json": sha256_file(REC / "capture_days.json"),
            "ledger_json": sha256_file(LEDGER_P),
        },
        "exp1_alignment_audit": e1,
        "exp2_extreme_skill_cv": e2,
        "exp3_spatial_regimes": e3,
        "exp4_intraseasonal_warnings": e4,
    }
    raw = json.dumps(out, separators=(",", ":"))
    assert not re.search(r"[\w.]+@[\w.]+\.\w", raw), "Email address detected in study_results.json!"
    out_p = RESULTS_DIR / "study_results.json"
    out_p.write_text(json.dumps(out, indent=1) + "\n")
    print(f"=== Saved {out_p} ({out_p.stat().st_size:,} bytes) in {out['runtime_sec']}s ===")


if __name__ == "__main__":
    main()
