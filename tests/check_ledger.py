#!/usr/bin/env python3
"""Recompute the page's main numbers from the raw rows by a separate route (timestamps, not list positions). Exits 1 on any mismatch."""
import datetime as dt, json, pathlib, sqlite3
P4 = pathlib.Path(__file__).resolve().parents[1]; REC = P4 / "data" / "records"; D = json.loads((P4 / "web/data/ledger.json").read_text())
con = sqlite3.connect(f"file:{REC / 'p4_forecast.sqlite'}?mode=ro", uri=True); by = {p["n"]: p for p in D["places"]}; bad = []; tot = {k: [0, 0, 0] for k in ("e", "g", "y")}; diff = []; wet = []
def eq(name, a, b, tol=0):
    if abs(a - b) > tol: bad.append((name, a, b))
hour = dt.timedelta(hours=1); base = dt.datetime(2025, 6, 1)
for line in (REC / "aligned_sample_hourly.jsonl").open():
    w = json.loads(line); name, o = con.execute("SELECT district, imd_daily_json FROM monsoon2025_district_backtest WHERE obj_id=?", (w["obj_id"],)).fetchone(); o = json.loads(o); t0 = dt.datetime.fromisoformat(w["t0"]); c = {k: [0, 0, 0] for k in tot}
    E, G = ({t0 + hour * i: v for i, v in enumerate(w[m])} for m in ("ecmwf_ifs025", "gfs_seamless"))
    for d in range(1, 122):
        end = base + dt.timedelta(days=d, hours=3); hrs = [end - hour * k for k in range(24)]                    # hours ending 04:00 UTC on D-1 to 03:00 UTC on D, i.e. 08:30 to 08:30 IST
        f = dict(e=sum(E[h] for h in hrs), g=sum(G[h] for h in hrs), y=o[d - 1]); diff.append(abs(f["e"] - o[d]))
        for k, v in f.items(): c[k][0] += o[d] >= 64.5 and v >= 64.5; c[k][1] += o[d] >= 64.5 > v; c[k][2] += v >= 64.5 > o[d]
        wet.append((f["e"], o[d] >= 64.5))
    p = by[name]; eq(name + " heavy", c["e"][0] + c["e"][1], p["hv"]); eq(name + " ecmwf hits", c["e"][0], p["eh"]); eq(name + " ecmwf false", c["e"][2], p["ef"]); eq(name + " gfs hits", c["g"][0], p["gh"]); eq(name + " gfs false", c["g"][2], p["gf"])
    for k in tot: tot[k] = [a + b for a, b in zip(tot[k], c[k])]
for k, s in (("e", "ecmwf"), ("g", "gfs"), ("y", "same")):
    h = D["pooled"][s]["heavy"]; eq(s, 0, sum(abs(a - b) for a, b in zip(tot[k], (h["h"], h["m"], h["f"]))))
eq("ecmwf mae", sum(diff) / len(diff), D["pooled"]["ecmwf"]["mae"], 1e-3); n = tot["e"][0] + tot["e"][1]; wet.sort(key=lambda t: -t[0]); eq("equal alarms", sum(x for _, x in wet[:n]) / n, D["equal_alarms"]["ecmwf"]["share"], 0.004)
days = json.loads((REC / "capture_days.json").read_text()); eq("warning days", len(days), len(D["warnings"]["log"]))
print("districts", len(by), "heavy", n, "hits/misses/false", tot, "PASS" if not bad else bad[:10]); raise SystemExit(bool(bad))
