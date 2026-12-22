#!/usr/bin/env python3
"""Does the Monsoon 2025 back-test compare the same 24 hours?

IMD dates a day's rain by the morning it ends: the value for day D is rain from 08:30 IST on D-1 to 08:30 IST on D
(03:00 to 03:00 UTC). The 756-district back-test compared it with Open-Meteo's daily sum for calendar day D in IST.
This fetches HOURLY forecasts for a random sample of districts and scores both windows on the same days.

Reads the back-test database read-only. Writes data/records/aligned_sample_hourly.jsonl (resumable, one row per district).
"""
import argparse, json, pathlib, random, sqlite3, time, urllib.parse, urllib.request
P4 = pathlib.Path(__file__).resolve().parents[1]; REC = P4 / "data" / "records"; OUT = REC / "aligned_sample_hourly.jsonl"
URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"; UA = "forecast-ledger/0.1 (open-data research; polite, single-threaded)"
MODELS = ["gfs_seamless", "ecmwf_ifs025"]; SEED, GAP_S = 20251222, 5.1

def main():
    a = argparse.ArgumentParser(); a.add_argument("--n", type=int, default=75); a.add_argument("--gap", type=float, default=GAP_S); o = a.parse_args(); n, gap = o.n, max(GAP_S, o.gap)
    con = sqlite3.connect(f"file:{REC / 'p4_forecast.sqlite'}?mode=ro", uri=True)
    rows = con.execute("SELECT obj_id, lat, lon FROM monsoon2025_district_backtest WHERE grid_status='mainland_025_cell' ORDER BY obj_id").fetchall()
    pick = random.Random(SEED).sample(rows, n); done = {json.loads(l)["obj_id"] for l in OUT.open()} if OUT.exists() else set()
    for obj, lat, lon in pick:
        if obj in done: continue
        q = urllib.parse.urlencode(dict(latitude=lat, longitude=lon, start_date="2025-05-30", end_date="2025-09-30", hourly="precipitation", models=",".join(MODELS), timezone="UTC"))
        for k in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(f"{URL}?{q}", headers={"User-Agent": UA}), timeout=60) as r: d = json.load(r)["hourly"]; break
            except Exception as e:
                print("retry", obj, e, flush=True); time.sleep(60 * (k + 1))
        else: raise SystemExit("gave up; run again to resume")
        row = dict(obj_id=obj, t0=d["time"][0], n=len(d["time"]), **{m: d[f"precipitation_{m}"] for m in MODELS})
        with OUT.open("a") as f: f.write(json.dumps(row, separators=(",", ":")) + "\n")
        time.sleep(gap)
    print("done", n)
main()
