#!/usr/bin/env python3
"""Build web/data/ledger.json: Monsoon 2025 forecast scores on IMD's own rain day, a "same as yesterday" baseline, and the live warning record.
Standard library only; reads the P4 database read-only. Usage: python3 src/ledger_export.py [--allow-partial]"""
import datetime as dt, json, math, pathlib, random, sqlite3, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from score_aligned import DAYS, REC, START, P4, window
T = {"rain": 2.5, "mod": 15.6, "heavy": 64.5}          # mm in a day; IMD's rainy day, moderate and heavy rain limits
SRC = ("ecmwf", "gfs", "same"); NEAR_KM, BLOCK, BOOT = 75, 7, 1000

def stats(pairs):                                       # additive sums, so blocks can be resampled without rereading the data
    s = [0.0] * 6 + [0] * 9
    for o, p in pairs:
        for k, v in enumerate((1, o, p, o * o, p * p, o * p)): s[k] += v
        for k, t in enumerate(T.values()):
            if o >= t: s[6 + 3 * k + (p < t)] += 1      # hit, miss
            elif p >= t: s[8 + 3 * k] += 1              # false alarm
    return s
def add(rows): return [sum(c) for c in zip(*rows)]
def corr(s):
    n, o, p, oo, pp, op = s[:6]; d = (oo - o * o / n) * (pp - p * p / n)
    return (op - o * p / n) / math.sqrt(d) if d > 0 else None
def read(s):
    out = dict(r=corr(s), bias=s[2] / s[1] - 1 if s[1] else None)
    for k, name in enumerate(T):
        h, m, f = s[6 + 3 * k:9 + 3 * k]; out[name] = dict(h=h, m=m, f=f, pod=h / (h + m) if h + m else None, far=f / (h + f) if h + f else None)
    return out
def km(a, b):
    p, q = math.radians(a[0]), math.radians(b[0]); x = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))
def rnd(x, n=4): return {k: rnd(v, n) for k, v in x.items()} if isinstance(x, dict) else [rnd(v, n) for v in x] if isinstance(x, list) else round(x, n) if isinstance(x, float) else x

def warnings(con):
    """One capture per IST day; colours 1 red, 2 orange, 3 yellow, 4 green. Uses each capture's own rows, so a district IMD had not refreshed keeps its older issue date."""
    days = json.loads((REC / "capture_days.json").read_text()); log = []; first = {}
    for day, c in sorted(days.items()):
        rows = con.execute("SELECT issue_date, district, day1_color, day2_color, day3_color, day4_color, day5_color FROM imd_warnings WHERE raw_sha256=?", (c["raw_sha256"],)).fetchall()
        n = [sum(r[2] == k for r in rows) for k in (1, 2, 3, 4)]; log.append(dict(d=day, n=len(rows), red=n[0], orange=n[1], yellow=n[2], green=n[3], stale=sum(r[0] < day for r in rows)))
        for r in rows:
            for lead in range(5): first[(r[1], (dt.date.fromisoformat(r[0]) + dt.timedelta(days=lead)).isoformat(), lead)] = r[2 + lead]
    keep = []
    for lead in range(1, 5):                            # was a warning given `lead` days ahead still a warning on the day?
        a = [(v, first[(k[0], k[1], 0)]) for k, v in first.items() if k[2] == lead and (k[0], k[1], 0) in first]
        early = [y for x, y in a if x < 4]; day0 = [x for x, y in a if y < 4]
        keep.append(dict(lead=lead, pairs=len(a), early=len(early), kept=sum(y < 4 for y in early), on_day=len(day0), foreseen=sum(x < 4 for x in day0)))
    return dict(log=log, lead=keep)

def main():
    rows = [json.loads(l) for l in (REC / "aligned_sample_hourly.jsonl").open()]; con = sqlite3.connect(f"file:{REC / 'p4_forecast.sqlite'}?mode=ro", uri=True)
    full = con.execute("SELECT count(*) FROM monsoon2025_district_backtest WHERE grid_status='mainland_025_cell'").fetchone()[0]
    if len(rows) != full and "--allow-partial" not in sys.argv: raise SystemExit(f"{len(rows)} of {full} districts fetched; pass --allow-partial for a trial run")
    info, obs, fc = {}, {}, {s: {} for s in SRC}; cells = set()
    for w in rows:
        i = w["obj_id"]; name, lat, lon, o, gla, glo = con.execute("SELECT district, lat, lon, imd_daily_json, imd_grid_lat, imd_grid_lon FROM monsoon2025_district_backtest WHERE obj_id=?", (i,)).fetchone(); cells.add((gla, glo))
        info[i], o, t0 = (name, lat, lon), json.loads(o), dt.datetime.fromisoformat(w["t0"]); obs[i] = o[1:]; fc["same"][i] = o[:-1]
        for s, m in (("ecmwf", "ecmwf_ifs025"), ("gfs", "gfs_seamless")):
            fc[s][i] = [window(w[m], t0, dt.datetime.combine(START + dt.timedelta(days=d - 1), dt.time(3))) for d in range(1, DAYS)]    # 03:00 UTC on D-1 to 03:00 UTC on D
    ids = sorted(info); nd = DAYS - 1; gaps = sum(x is None for s in SRC for i in ids for x in fc[s][i])
    if gaps: raise SystemExit(f"{gaps} missing forecast values")
    pairs = lambda s, i, a=0, b=nd: zip(obs[i][a:b], fc[s][i][a:b])
    blocks = {s: [add([stats(pairs(s, i, a, min(a + BLOCK, nd))) for i in ids]) for a in range(0, nd, BLOCK)] for s in SRC}; pooled = {s: read(add(blocks[s])) for s in SRC}
    for s in SRC: pooled[s]["mae"] = sum(abs(o - p) for i in ids for o, p in pairs(s, i)) / (nd * len(ids))
    g = random.Random(11); nb = len(blocks["gfs"]); boot = {s: [] for s in SRC}
    for _ in range(BOOT):
        pick = [g.randrange(nb) for _ in range(nb)]
        for s in SRC: boot[s].append(read(add([blocks[s][k] for k in pick])))
    def ci(v): v = sorted(v); return [v[int(.025 * len(v))], v[int(.975 * len(v)) - 1]]
    for s in SRC: pooled[s]["ci"] = dict(r=ci([b["r"] for b in boot[s]]), heavy_pod=ci([b["heavy"]["pod"] for b in boot[s]]), heavy_far=ci([b["heavy"]["far"] for b in boot[s]]))
    lead = dict(r=ci([a["r"] - b["r"] for a, b in zip(boot["ecmwf"], boot["gfs"])]), heavy_pod=ci([a["heavy"]["pod"] - b["heavy"]["pod"] for a, b in zip(boot["ecmwf"], boot["gfs"])]))
    near = {i: [j for j in ids if j != i and km(info[i][1:], info[j][1:]) <= NEAR_KM] for i in ids}; H = T["heavy"]; miss = {}
    around = {i: [any(obs[j][d] >= H for j in near[i]) for d in range(nd)] for i in ids}
    dry = [around[i][d] for i in ids for d in range(nd) if obs[i][d] < H]
    for s in ("ecmwf", "gfs"):
        fa = [(i, d) for i in ids for d in range(nd) if fc[s][i][d] >= H and obs[i][d] < H]
        miss[s] = dict(false=len(fa), nearby=sum(around[i][d] for i, d in fa), some_rain=sum(obs[i][d] >= T["mod"] for i, d in fa), dry=sum(obs[i][d] < T["rain"] for i, d in fa))
        ms = [fc[s][i][d] for i in ids for d in range(nd) if obs[i][d] >= H]; miss[s].update(missed=sum(x < H for x in ms), missed_called_mod=sum(T["mod"] <= x < H for x in ms), missed_called_dry=sum(x < T["rain"] for x in ms))
    miss["base_nearby"] = sum(dry) / len(dry)
    seen = sum(x >= H for i in ids for x in obs[i]); equal = {}      # same number of alarms for everyone: each forecast's own top `seen` district-days
    for s in SRC:
        top = sorted(((fc[s][i][d], obs[i][d]) for i in ids for d in range(nd)), key=lambda t: -t[0]); cut = top[seen - 1][0]; above = [o for p, o in top if p > cut]; tie = [o for p, o in top if p == cut]
        hits = sum(o >= H for o in above) + (seen - len(above)) * sum(o >= H for o in tie) / len(tie); equal[s] = dict(cut_mm=cut, share=hits / seen)
    D = []
    for i in ids:
        e, f, y = (read(stats(pairs(s, i))) for s in SRC); D.append(dict(n=info[i][0], la=round(info[i][1], 3), lo=round(info[i][2], 3), mm=round(sum(obs[i])), e=e["r"], g=f["r"], y=y["r"], eb=e["bias"], gb=f["bias"], hv=e["heavy"]["h"] + e["heavy"]["m"], eh=e["heavy"]["h"], ef=e["heavy"]["f"], gh=f["heavy"]["h"], gf=f["heavy"]["f"], rn=e["rain"]["h"] + e["rain"]["m"], er=e["rain"]["h"], efr=e["rain"]["f"]))
    months = []
    for m, a, b in (("June", 0, 29), ("July", 29, 60), ("August", 60, 91), ("September", 91, 121)):
        z = {s: read(add([stats(pairs(s, i, a, b)) for i in ids])) for s in SRC}; months.append(dict(m=m, heavy=z["gfs"]["heavy"]["h"] + z["gfs"]["heavy"]["m"], **{s: dict(r=z[s]["r"], pod=z[s]["heavy"]["pod"], far=z[s]["heavy"]["far"]) for s in SRC}))
    out = dict(built=dt.date.today().isoformat(), partial=len(rows) != full, districts=len(ids), days=nd, first=(START + dt.timedelta(days=1)).isoformat(), last=(START + dt.timedelta(days=DAYS - 1)).isoformat(), pairs=nd * len(ids), cells=len(cells), near_km=NEAR_KM, limits=T,
               pooled=pooled, ecmwf_minus_gfs=lead, heavy_errors=miss, equal_alarms=dict(alarms=seen, **equal), day_check=json.loads((REC / 'aligned_sample_scores.json').read_text()), months=months, places=D, warnings=warnings(con))
    (P4 / "web" / "data" / "ledger.json").write_text(json.dumps(rnd(out), separators=(",", ":"))); show = {k: v for k, v in out.items() if k not in ("places",)}; print(json.dumps(rnd(show, 3), indent=None))
if __name__ == "__main__": main()
