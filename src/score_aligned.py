#!/usr/bin/env python3
"""Score the hourly sample two ways on identical days: calendar day (as the back-test did) and IMD's 08:30-08:30 day.
Standard library only. Writes data/records/aligned_sample_scores.json."""
import datetime as dt, json, math, pathlib, random, sqlite3
P4 = pathlib.Path(__file__).resolve().parents[1]; REC = P4 / "data" / "records"; START = dt.date(2025, 6, 1); DAYS = 122; T = (2.5, 15.6, 64.5)

def window(h, t0, start_utc):            # sum of the 24 hourly values ending in (start, start+24h]; Open-Meteo's value at hour t is rain in the hour before t
    i = int((start_utc - t0).total_seconds() // 3600); v = h[i + 1:i + 25]
    return None if i < 0 or len(v) < 24 or any(x is None for x in v) else sum(v)

def score(pairs):
    n = len(pairs); mo = sum(o for o, _ in pairs) / n; mp = sum(p for _, p in pairs) / n
    r = sum((o - mo) * (p - mp) for o, p in pairs) / math.sqrt(sum((o - mo) ** 2 for o, _ in pairs) * sum((p - mp) ** 2 for _, p in pairs))
    out = dict(n=n, r=round(r, 3), mae=round(sum(abs(o - p) for o, p in pairs) / n, 2), bias_pct=round(100 * (mp / mo - 1), 1))
    for t in T:
        h = sum(o >= t and p >= t for o, p in pairs); m = sum(o >= t and p < t for o, p in pairs); f = sum(o < t and p >= t for o, p in pairs)
        out[f"ge_{t}"] = dict(observed=h + m, pod=round(h / (h + m), 3), far=round(f / (h + f), 3) if h + f else None, csi=round(h / (h + m + f), 3))
    return out

def sums(pairs): return [sum(c) for c in zip(*((1, o, p, o * o, p * p, o * p) for o, p in pairs))]
def corr(z, ids):
    n, o, p, oo, pp, op = (sum(c) for c in zip(*(z[k] for k in ids)))
    return (op - o * p / n) / math.sqrt((oo - o * o / n) * (pp - p * p / n))

def main():
    con = sqlite3.connect(f"file:{REC / 'p4_forecast.sqlite'}?mode=ro", uri=True); res = {}; per = {}
    rows = [json.loads(l) for l in (REC / "aligned_sample_hourly.jsonl").open()]; chk = []
    for m, col in (("gfs_seamless", "gfs"), ("ecmwf_ifs025", "ecmwf")):
        cal, imd = {}, {}
        for w in rows:
            obs, daily = (json.loads(x) for x in con.execute(f"SELECT imd_daily_json, {col}_daily_json FROM monsoon2025_district_backtest WHERE obj_id=?", (w["obj_id"],)).fetchone())
            t0 = dt.datetime.fromisoformat(w["t0"]); c, i = [], []
            for d in range(DAYS):
                day = dt.datetime.combine(START + dt.timedelta(days=d), dt.time())
                a = window(w[m], t0, day - dt.timedelta(hours=5)); b = window(w[m], t0, day - dt.timedelta(hours=21))   # 00:30 IST start (nearest whole hour to midnight IST); 03:00 UTC on D-1
                if a is None or b is None: continue
                c.append((obs[d], a)); i.append((obs[d], b)); chk.append(abs(a - daily[d]))
            cal[w["obj_id"]], imd[w["obj_id"]] = c, i
        flat = lambda z, ids: [p for k in ids for p in z[k]]; ids = list(cal); rnd = random.Random(7)
        si, sc = ({k: sums(z[k]) for k in ids} for z in (imd, cal))      # per-district sums, so each resample only adds them up
        diff = sorted(round(corr(si, s), 3) - round(corr(sc, s), 3) for s in ([rnd.choice(ids) for _ in ids] for _ in range(200)))
        res[col] = dict(calendar_day=score(flat(cal, ids)), imd_day=score(flat(imd, ids)), r_gain_95ci=[round(diff[4], 3), round(diff[194], 3)])
    chk.sort(); out = dict(districts=len(rows), seed=20251222, median_abs_gap_to_stored_daily_mm=round(chk[len(chk) // 2], 3), scores=res)
    (REC / "aligned_sample_scores.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))
if __name__ == "__main__": main()
