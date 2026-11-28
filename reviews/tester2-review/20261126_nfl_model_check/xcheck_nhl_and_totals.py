import hashlib, json, glob, pickle
from pathlib import Path
import numpy as np
import pandas as pd

NHL = Path("/workspace/nhl-sog")
TOT = Path("/workspace/nfl-props/sidecars/totals_model")

def sha1_file(p: Path) -> str:
    return hashlib.sha1(p.read_bytes()).hexdigest()

def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

print("=" * 70)
print("A. NHL SOG CROSS-CHECK")
print("=" * 70)
cur = (NHL / "models/CURRENT").read_text().strip()
m_txt = NHL / f"models/model_{cur}.txt"
m_json = json.loads((NHL / f"models/model_{cur}.json").read_text())
h10 = sha256_file(m_txt)[:10]
print(f"CURRENT={cur}, sha256[:10]={h10}, MATCH={cur == h10}")
print(f"model json keys: k={m_json.get('k')}, n_rows={m_json.get('n_train') or m_json.get('n_rows')}, n_feat={len(m_json.get('features', []))}")

# Graded CSVs
gfiles = sorted((NHL / "graded").glob("2026*.csv"))
gdfs = []
for f in gfiles:
    d = pd.read_csv(f)
    d["_file"] = f.name
    gdfs.append(d)
gdf = pd.concat(gdfs, ignore_index=True)
print(f"graded/2026*.csv: {len(gfiles)} files, {len(gdf)} rows, unique model_hash={gdf['model_hash'].unique().tolist()}")
print("status counts:", gdf["status"].value_counts(dropna=False).to_dict())

# Load s2026.pkl
s26 = pd.read_pickle(NHL / "data/s2026.pkl")
print(f"s2026.pkl: {len(s26)} rows, max_date={s26['date'].max()}, n_games={s26['game_id'].nunique()}")
# Team-game SOG average
tg_sog = s26.groupby(["game_id", "team"])["sog"].sum()
print(f"s2026.pkl mean SOG/team-game: {tg_sog.mean():.2f}")

# Challenger team_games.pkl
ctg = pd.read_pickle(NHL / "challenger/team_games.pkl")
dcol = "date" if "date" in ctg.columns else [c for c in ctg.columns if "date" in c.lower()][0]
print(f"challenger/team_games.pkl: {len(ctg)} rows, max_{dcol}={ctg[dcol].max()}")

# Check VOID_dnp against s2026.pkl
dnp = gdf[gdf["status"] == "VOID_dnp"].copy()
s26_key = s26.copy()
s26_key["date_str"] = pd.to_datetime(s26_key["date"]).dt.strftime("%Y-%m-%d")
s26_lookup = s26_key.set_index(["date_str", "player_id"])["sog"].to_dict()
dnp["date_str"] = dnp["_file"].str.slice(0, 4) + "-" + dnp["_file"].str.slice(4, 6) + "-" + dnp["_file"].str.slice(6, 8)
dnp["played_sog"] = [s26_lookup.get((r.date_str, int(r.player_id))) if pd.notna(r.player_id) else None for r in dnp.itertuples()]
false_dnp = dnp[dnp["played_sog"].notna()]
has_c = false_dnp["line_C"].notna() if "line_C" in false_dnp.columns else pd.Series(False, index=false_dnp.index)
print(f"VOID_dnp total={len(dnp)}, actually played in s2026.pkl={len(false_dnp)}, of which have line_C={int(has_c.sum())}")
print("False VOID_dnp by file:", false_dnp["_file"].value_counts().to_dict())

# OK lines metrics
ok = gdf[gdf["status"] == "OK"].copy()
y = (ok["actual_sog"] > ok["line"]).astype(float)
pm = ok["p_model_over"].astype(float)
nv = ok["nv_over_D"].astype(float) if "nv_over_D" in ok.columns else ok["p_nv_over"].astype(float)
eps = 1e-12
ll_m = -np.mean(y * np.log(np.clip(pm, eps, 1 - eps)) + (1 - y) * np.log(np.clip(1 - pm, eps, 1 - eps)))
ll_nv = -np.mean(y * np.log(np.clip(nv, eps, 1 - eps)) + (1 - y) * np.log(np.clip(1 - nv, eps, 1 - eps)))
br_m = np.mean((pm - y) ** 2)
br_nv = np.mean((nv - y) ** 2)
print(f"OK lines (n={len(ok)}): mean p_model={100*pm.mean():.2f}%, actual={100*y.mean():.2f}%, nv={100*nv.mean():.2f}%")
print(f"  LogLoss model={ll_m:.4f} vs nv={ll_nv:.4f}; Brier model={br_m:.4f} vs nv={br_nv:.4f}")
if "z_clv" in ok.columns:
    z = ok["z_clv"].dropna()
    print(f"  z_clv (n={len(z)}): {z.mean():+.4f}")

# Majority graded_sides.csv
maj = pd.read_csv(NHL / "majority/graded_sides.csv")
dec = maj[maj["result"].isin(["W", "L"])].copy()
v_cnt = (maj["result"] == "void").sum()
print(f"\nmajority/graded_sides.csv: total={len(maj)}, decided={len(dec)}, void={v_cnt}")
print(f"  All: {(dec['result']=='W').sum()}-{(dec['result']=='L').sum()} ({100*(dec['result']=='W').mean():.1f}%), {dec['units'].sum():+.2f}u")
# in-band (>= -150)
pcol = "price_used" if "price_used" in dec.columns else ("price" if "price" in dec.columns else [c for c in dec.columns if "price" in c][0])
inb = dec[dec[pcol] >= -150]
print(f"  In-band (>=-150, col={pcol}): {(inb['result']=='W').sum()}-{(inb['result']=='L').sum()} ({100*(inb['result']=='W').mean():.1f}%), {inb['units'].sum():+.2f}u")
if "agrees" in inb.columns:
    a5 = inb[inb["agrees"] >= 5]
    print(f"  5+ of 7 in-band: {(a5['result']=='W').sum()}-{(a5['result']=='L').sum()} ({100*(a5['result']=='W').mean():.1f}%), {a5['units'].sum():+.2f}u")

# Fliff prices check
fliff_files = sorted((NHL / "fliff_prices").glob("*.csv"))
if fliff_files:
    fdf = pd.concat([pd.read_csv(f) for f in fliff_files], ignore_index=True)
    bsa = fdf["beats_shop_at"].astype(str).str.lower().isin(["true", "1"]).sum() if "beats_shop_at" in fdf.columns else -1
    print(f"\nfliff_prices/*.csv: {len(fliff_files)} files, {len(fdf)} rows, beats_shop_at=True: {bsa}")

print("\n" + "=" * 70)
print("B. NFL TOTALS MODEL CROSS-CHECK")
print("=" * 70)
if TOT.exists():
    fsha = (TOT / "models/FROZEN.sha1").read_text().strip().split()[0]
    asha = sha1_file(TOT / "models/frozen_config.json")
    print(f"FROZEN.sha1={fsha}, actual={asha}, MATCH={fsha == asha}")
    for p in sorted(TOT.rglob("*.json")) + sorted(TOT.rglob("*.md")) + sorted(TOT.rglob("*.txt")):
        if p.name in ("frozen_config.json", "backtest_results.json", "SUMMARY.md", "README.md") or "leak" in p.name.lower() or "replay" in p.name.lower():
            print(f"  {p.relative_to(TOT)} ({p.stat().st_size} bytes)")
    bt_json = list(TOT.rglob("*backtest*.json")) + list(TOT.rglob("*results*.json"))
    for j in bt_json:
        print(f"  --- {j.relative_to(TOT)} ---")
        print(j.read_text()[:1200])
