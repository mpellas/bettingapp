import hashlib, json, os, glob
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd

NFL = Path("/workspace/nfl-props")
PF = Path("/workspace/props-finder")

def sha1_file(p: Path) -> str:
    return hashlib.sha1(p.read_bytes()).hexdigest()

def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

print("=" * 72)
print("SECTION 3: WEEK-12 THANKSGIVING CAPTURE & PREGAME HEALTH")
print("=" * 72)
for tag in ["D", "C", "pulled"]:
    p = NFL / f"data/lines/snap_2026_wk12_{tag}.csv"
    df = pd.read_csv(p)
    print(f"\nsnap_2026_wk12_{tag}.csv: {len(df)} rows, cols={list(df.columns)[:12]}")
    if len(df) and "event_id" in df.columns:
        cols = [c for c in ["event_id", "game_id", "kickoff_at_capture_utc", "kickoff_actual_utc", "captured_at_utc", "minutes_before_kickoff"] if c in df.columns]
        g = df.groupby("event_id").agg(
            n=("event_id", "size"),
            **{c: (c, "first") for c in cols if c != "event_id"}
        ).reset_index()
        print(g.to_string(index=False))

print("\nPregame files in data/predictions/2026_wk12/:")
pg_dir = NFL / "data/predictions/2026_wk12"
for mf in sorted(pg_dir.glob("*.meta.json")):
    meta = json.loads(mf.read_text())
    stem = mf.name.replace(".meta.json", "")
    csv_p = pg_dir / f"{stem}.csv"
    pq_p = pg_dir / f"{stem}.parquet"
    csv_sha_exp = (pg_dir / f"{stem}.csv.sha256").read_text().strip().split()[0]
    pq_sha_exp = (pg_dir / f"{stem}.parquet.sha256").read_text().strip().split()[0]
    csv_ok = sha256_file(csv_p) == csv_sha_exp
    pq_ok = sha256_file(pq_p) == pq_sha_exp
    df_pg = pd.read_csv(csv_p)
    voids_pg = pd.read_csv(pg_dir / f"{stem}_voids.csv")
    print(f"  {stem}: created={meta.get('created_utc') or meta.get('created')}, rows={len(df_pg)}, voids={len(voids_pg)}, csv_sha256_ok={csv_ok}, pq_sha256_ok={pq_ok}")
    print(f"    meta keys: { {k: meta[k] for k in list(meta.keys())[:10]} }")
    if "event_id" in df_pg.columns:
        print("    by event_id:", df_pg.groupby("event_id").size().to_dict())
    elif "game_id" in df_pg.columns:
        print("    by game_id:", df_pg.groupby("game_id").size().to_dict())

# Check snapshots timeline on 2026-11-26 for the 4 early/Thanksgiving games
print("\nRaw snapshot capture timeline for wk12 games (401873079 GB@LA, 401873081 CHI@DET, 401873080 PHI@DAL, 401873082 KC@BUF):")
for eid, label, kick in [
    ("401873079", "GB@LA", "2026-11-26T01:00:00Z"),
    ("401873081", "CHI@DET", "2026-11-26T18:00:00Z"),
    ("401873080", "PHI@DAL", "2026-11-26T21:30:00Z"),
    ("401873082", "KC@BUF", "2026-11-27T01:20:00Z"),
]:
    files = sorted(glob.glob(str(NFL / f"data/snapshots/2026-11-2*/{eid}_100_*_p1.json")))
    ts_list = [Path(f).name.split("_")[2] for f in files]
    kick_dt = datetime.fromisoformat(kick.replace("Z", "+00:00"))
    # check captures in D (<= kick-3h) and C ([kick-30m, kick))
    d_ts, c_ts = [], []
    for t in ts_list:
        dt = datetime.strptime(t, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        mins = (kick_dt - dt).total_seconds() / 60.0
        if mins >= 180:
            d_ts.append((t, round(mins, 1)))
        elif 0 < mins <= 30:
            c_ts.append((t, round(mins, 1)))
    print(f"  {eid} ({label}, kick {kick}): total_p1={len(ts_list)}, first={ts_list[0] if ts_list else None}, last={ts_list[-1] if ts_list else None}")
    print(f"    D_caps={len(d_ts)} (last={d_ts[-1] if d_ts else None}), C_caps={len(c_ts)} (last={c_ts[-1] if c_ts else None})")

# Check snapshots_inactives and sidecars/inactives
print("\ndata/snapshots_inactives/ summary:")
inact_dir = NFL / "data/snapshots_inactives"
for sub in sorted(inact_dir.iterdir()):
    if sub.is_dir():
        files = list(sub.glob("*"))
        print(f"  {sub.name}: {len(files)} files")
print("\nsidecars/inactives/ contents:")
for p in sorted((NFL / "sidecars/inactives").iterdir()):
    print(f"  {p.name} ({p.stat().st_size} bytes)")
# Also check where Oct 25 inactives came from in props-finder / nfl-props
for p in sorted(glob.glob(str(NFL / "data/cache/*inact*"))):
    print(f"  cache inact: {p}")

print("\n" + "=" * 72)
print("SECTION 4: PRICE-SHOP V2 & SHADOW-MODELLED LEDGER")
print("=" * 72)
sm_ledger_p = PF / "analysis/shadow_modelled_ledger.csv"
sm_df = pd.read_csv(sm_ledger_p)
print(f"shadow_modelled_ledger.csv: {len(sm_df)} rows, cols={list(sm_df.columns)}")
if "result" in sm_df.columns:
    print("result counts:\n", sm_df["result"].value_counts(dropna=False))
for col in ["status", "grade", "outcome", "source_file", "run", "date", "week"]:
    if col in sm_df.columns:
        print(f"  {col} counts:", sm_df[col].value_counts(dropna=False).to_dict())
if "units" in sm_df.columns:
    print(f"  total units (non-null): {sm_df['units'].dropna().sum():+.2f} on {sm_df['units'].notna().sum()} rows")
print("\nFirst 3 rows of shadow_modelled_ledger.csv:")
print(sm_df.head(3).to_string())

nov26_sm = PF / "analysis/nov26/shadow_modelled_20261126_1620.csv"
print(f"\nnov26 shadow_modelled_20261126_1620.csv: sha1={sha1_file(nov26_sm)} (expected 0895b84b9b42dd95bb6ebe9ff15a0ee919d32108, MATCH={sha1_file(nov26_sm)=='0895b84b9b42dd95bb6ebe9ff15a0ee919d32108'})")
n26_df = pd.read_csv(nov26_sm)
print(f"  rows={len(n26_df)}, cols={list(n26_df.columns)}")

# Price-shop v2 runs
print("\nPrice-shop v2 runs (analysis/nov01/all_sides_v2_*.csv):")
for f in sorted((PF / "analysis/nov01").glob("all_sides_v2_*.csv")):
    if "evidence" in f.name or "dryrun" in f.name:
        continue
    d = pd.read_csv(f)
    pass_cnt = (d["status"] == "PASS").sum() if "status" in d.columns else (d["decision"] == "PASS").sum() if "decision" in d.columns else -1
    sharp2 = (d["n_sharp"] >= 2).sum() if "n_sharp" in d.columns else -1
    print(f"  {f.name:38s}: rows={len(d):4d}, PASS={pass_cnt}, n_sharp>=2={sharp2}, cols_sample={list(d.columns)[:8]}")

print("\n" + "=" * 72)
print("SECTION 5: SPREAD PAPER MODEL LEDGER")
print("=" * 72)
sp_picks = pd.read_csv(NFL / "sidecars/spread_model/shadow/forward_picks.csv")
print(f"forward_picks.csv: {len(sp_picks)} rows")
print(sp_picks[["game_id", "pick_team", "pick_line", "pick_price", "pick_edge", "p_model", "nv", "D_captured_utc", "d_hours_before", "line_close", "price_close", "close_captured_utc", "pick_result", "in_band"]].to_string(index=False))

# Check raw schedules.parquet for wk12 results
sched_raw = NFL / "data/cache/raw/schedules.parquet"
if sched_raw.exists():
    sc = pd.read_parquet(sched_raw)
    w12 = sc[(sc["season"] == 2026) & (sc["week"] == 12)]
    print(f"\ndata/cache/raw/schedules.parquet wk12: {len(w12)} games, with home_score non-null: {w12['home_score'].notna().sum()}")
    print(w12[["game_id", "gameday", "away_team", "home_team", "away_score", "home_score"]].head(6).to_string(index=False))
