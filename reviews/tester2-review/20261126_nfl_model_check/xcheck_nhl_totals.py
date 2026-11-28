import hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd

NHL = Path("/workspace/nhl-sog")
TOT = Path("/workspace/nfl-props/sidecars/totals_model")

s26 = pd.read_pickle(NHL / "data/s2026.pkl")
print("s26 cols:", list(s26.columns))
gcol = "gid" if "gid" in s26.columns else [c for c in s26.columns if "game" in c.lower() and "id" in c.lower()][0]
dcol = [c for c in s26.columns if "date" in c.lower()][0]
pcol = "pid" if "pid" in s26.columns else [c for c in s26.columns if "player" in c.lower() and "id" in c.lower()][0]
scol = "sog" if "sog" in s26.columns else [c for c in s26.columns if "shot" in c.lower()][0]
tcol = "team" if "team" in s26.columns else [c for c in s26.columns if "team" in c.lower()][0]
print(f"s2026.pkl: rows={len(s26)}, max_{dcol}={s26[dcol].max()}, games={s26[gcol].nunique()}, mean_{scol}/team-game={s26.groupby([gcol, tcol])[scol].sum().mean():.2f}")

ctg = pd.read_pickle(NHL / "challenger/team_games.pkl")
cdcol = [c for c in ctg.columns if "date" in c.lower()][0]
print(f"challenger/team_games.pkl: rows={len(ctg)}, max_{cdcol}={ctg[cdcol].max()}")

gfiles = sorted((NHL / "graded").glob("2026*.csv"))
gdf = pd.concat([pd.read_csv(f).assign(_file=f.name) for f in gfiles], ignore_index=True)
print("graded cols:", list(gdf.columns))

dnp = gdf[gdf["status"] == "VOID_dnp"].copy()
s26["d_str"] = pd.to_datetime(s26[dcol]).dt.strftime("%Y-%m-%d")
s26_lk = s26.set_index(["d_str", pcol])[scol].to_dict()
dnp["d_str"] = dnp["_file"].str.slice(0,4)+"-"+dnp["_file"].str.slice(4,6)+"-"+dnp["_file"].str.slice(6,8)
gpid = "nhl_id" if "nhl_id" in dnp.columns else ("player_id" if "player_id" in dnp.columns else "pid")
dnp["played"] = [s26_lk.get((r.d_str, int(getattr(r, gpid)))) if pd.notna(getattr(r, gpid)) else None for r in dnp.itertuples()]
fdnp = dnp[dnp["played"].notna()]
c_cand = [c for c in ["nv_over_C", "p_nv_over_C", "line_C", "over_C", "C_over", "nv_C"] if c in fdnp.columns]
has_c = fdnp[c_cand[0]].notna() if c_cand else pd.Series(False, index=fdnp.index)
print(f"VOID_dnp={len(dnp)}, played_in_s2026={len(fdnp)}, has_C({c_cand[:1]})={int(has_c.sum())}, by_file={fdnp['_file'].value_counts().to_dict()}")

ok = gdf[gdf["status"] == "OK"].copy()
ac_col = "actual_sog" if "actual_sog" in ok.columns else ("sog" if "sog" in ok.columns else "actual")
ln_col = "line_D" if "line_D" in ok.columns else "line"
y = (ok[ac_col] > ok[ln_col]).astype(float)
pm_col = "p_model_over" if "p_model_over" in ok.columns else "p_over"
pm = ok[pm_col].astype(float)
nv_col = [c for c in ["nv_over_D", "p_nv_over", "nv_over", "p_dk_nv_over", "nv_D"] if c in ok.columns][0]
nv = ok[nv_col].astype(float)
eps = 1e-12
ll_m = -np.mean(y*np.log(np.clip(pm,eps,1-eps))+(1-y)*np.log(np.clip(1-pm,eps,1-eps)))
ll_nv = -np.mean(y*np.log(np.clip(nv,eps,1-eps))+(1-y)*np.log(np.clip(1-nv,eps,1-eps)))
br_m = np.mean((pm-y)**2); br_nv = np.mean((nv-y)**2)
print(f"OK (n={len(ok)}): {pm_col}={100*pm.mean():.2f}%, actual={100*y.mean():.2f}%, {nv_col}={100*nv.mean():.2f}%")
print(f"  LogLoss {ll_m:.4f} vs {ll_nv:.4f}; Brier {br_m:.4f} vs {br_nv:.4f}")
for zc in ["z_clv", "clv_z", "z_clv_same_line"]:
    if zc in ok.columns:
        z = ok[zc].dropna()
        print(f"  {zc} (n={len(z)}): {z.mean():+.4f}")

maj = pd.read_csv(NHL / "majority/graded_sides.csv")
print("maj cols:", list(maj.columns))
dec = maj[maj["result"].isin(["W","L"])]
v_cnt = (maj["result"]=="void").sum()
pr_col = [c for c in ["price_used", "price", "american", "used_price"] if c in dec.columns][0]
inb = dec[dec[pr_col] >= -150]
w_all, l_all = (dec["result"]=="W").sum(), (dec["result"]=="L").sum()
w_inb, l_inb = (inb["result"]=="W").sum(), (inb["result"]=="L").sum()
print(f"Majority: dec={len(dec)}, void={v_cnt}, all={w_all}-{l_all} ({dec['units'].sum():+.2f}u); inb={w_inb}-{l_inb} ({inb['units'].sum():+.2f}u)")
ac_list = [c for c in ["agrees_7", "agrees", "agrees_n", "n_agree"] if c in inb.columns]
if ac_list:
    a5 = inb[inb[ac_list[0]] >= 5]
    print(f"  5+ of 7 inb: {(a5['result']=='W').sum()}-{(a5['result']=='L').sum()} ({100*(a5['result']=='W').mean():.1f}%), {a5['units'].sum():+.2f}u")

fliff_files = sorted((NHL / "fliff_prices").glob("*.csv"))
fdf = pd.concat([pd.read_csv(f) for f in fliff_files], ignore_index=True)
bsa = fdf["beats_shop_at"].astype(str).str.lower().isin(["true","1"]).sum()
print(f"Fliff: {len(fdf)} rows, beats_shop_at=True: {bsa}")

print("\n=== NFL TOTALS MODEL ===")
fsha = (TOT / "models/FROZEN.sha1").read_text().strip().split()[0]
asha = hashlib.sha1((TOT / "models/frozen_config.json").read_bytes()).hexdigest()
print(f"FROZEN.sha1={fsha}, actual={asha}, MATCH={fsha==asha}")
for p in sorted(TOT.rglob("*.json")):
    if p.name != "frozen_config.json":
        print(f"  {p.relative_to(TOT)}: {p.read_text()[:500]}")
