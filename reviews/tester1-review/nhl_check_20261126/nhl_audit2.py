import glob, os, math
import numpy as np, pandas as pd
from scipy.stats import norm

s26 = pd.read_pickle('in/s2026.pkl')
s26_key = set(zip(s26['gameId'].astype(int), s26['playerId'].astype(int)))
s26_map = dict(zip(zip(s26['gameId'].astype(int), s26['playerId'].astype(int)), s26['shots']))

# 1. Investigate VOID_dnp on Nov 19 and Nov 21 (and all dates)
print("=== VOID_dnp AUDIT vs s2026.pkl ===")
gfiles = sorted(glob.glob('in/graded/2026*.csv'))
dfs = []
for f in gfiles:
    d = pd.read_csv(f); d['slate_date'] = os.path.basename(f).replace('.csv','')
    dfs.append(d)
G = pd.concat(dfs, ignore_index=True)
print("model_hash values in graded:", G['model_hash'].value_counts(dropna=False).to_dict())

vdnp = G[G.status == 'VOID_dnp'].copy()
vdnp['in_s26'] = [
    (int(g), int(p)) in s26_key if pd.notna(g) and pd.notna(p) else False
    for g, p in zip(vdnp.gameId, vdnp.nhl_id)
]
print(f"Total VOID_dnp={len(vdnp)}, ACTUALLY PLAYED in s2026.pkl={vdnp.in_s26.sum()}")
print("False VOID_dnp by date:")
print(vdnp.groupby('slate_date')['in_s26'].agg(['count','sum']).rename(columns={'count':'total_void_dnp','sum':'actually_played'}).query('actually_played > 0').to_string())

# 2. Check z-CLV, hit rate, units on OK rows (excluding pre-noon? check how grade_report does it)
print("\n=== MODEL-ONLY TRACK & CLV (RAW REBUILD FROM graded/*.csv) ===")
ok = G[G.status == 'OK'].copy()
# Check pre-noon flag or game_starts
ok['hit_over'] = (ok['actual'] > ok['line']).astype(float)
ok['lean_side'] = np.where(ok['p_model_over'] > ok['nv_over'], 'OVER', 'UNDER')
ok['lean_p'] = np.where(ok.lean_side=='OVER', ok.p_model_over, 1 - ok.p_model_over)
ok['lean_nv'] = np.where(ok.lean_side=='OVER', ok.nv_over, 1 - ok.nv_over)
ok['lean_edge'] = ok.lean_p - ok.lean_nv
ok['lean_hit'] = np.where(ok.lean_side=='OVER', ok.hit_over, 1 - ok.hit_over)
ok['lean_price'] = np.where(ok.lean_side=='OVER', ok.over, ok.under)
ok['u_dk'] = np.where(ok.lean_hit==1, np.where(ok.lean_price<0, 100/np.abs(ok.lean_price), ok.lean_price/100), -1.0)
# z-CLV: norm.ppf(nv_C_lean) - norm.ppf(nv_D_lean) where line == line_C
same_line = ok['nv_over_C'].notna() & (ok['line'] == ok['line_C'])
nv_c_lean = np.where(ok.lean_side=='OVER', ok.nv_over_C, 1 - ok.nv_over_C)
ok['z_clv'] = np.where(same_line, norm.ppf(np.clip(nv_c_lean, 1e-4, 1-1e-4)) - norm.ppf(np.clip(ok.lean_nv, 1e-4, 1-1e-4)), np.nan)
print(f"OK rows={len(ok)}, same-line C={same_line.sum()}, mean z-CLV={ok.z_clv.mean():+.4f}")
for thr in [0.01, 0.05]:
    sub = ok[ok.lean_edge >= thr]
    print(f"Model-only edge>={int(thr*100)}pt: n={len(sub)}, W-L={int(sub.lean_hit.sum())}-{int((1-sub.lean_hit).sum())} ({sub.lean_hit.mean():.3f} vs nv {sub.lean_nv.mean():.3f}), u={sub.u_dk.sum():+.2f}u, ROI={sub.u_dk.mean():+.2%}, z_clv={sub.z_clv.mean():+.4f}")

# 3. Rebuild Majority-of-tests from in/majority/graded_sides.csv + s2026.pkl
print("\n=== MAJORITY-OF-TESTS REBUILD ===")
maj = pd.read_csv('in/majority/graded_sides.csv')
maj_dec = maj[maj.result.isin(['W','L'])].copy()
# Verify each row's actual shots against s2026.pkl
mism = 0; checked = 0
for r in maj_dec.itertuples():
    k = (int(r.gameId), int(r.nhl_id))
    if k in s26_map:
        checked += 1
        act = float(s26_map[k])
        exp = 'W' if ((r.side=='OVER' and act>r.line) or (r.side=='UNDER' and act<r.line)) else 'L'
        if act != r.actual or exp != r.result: mism += 1
print(f"Majority total={len(maj)}, decided={len(maj_dec)}, void={(maj.result=='void').sum()}, pending={maj.result.isna().sum()}, checked_vs_s26={checked}, mismatches={mism}")
for lbl, sub in [('All', maj_dec), ('In-band (>=-150)', maj_dec[maj_dec.in_band==True]), ('Out-of-band (<-150)', maj_dec[maj_dec.in_band==False]), ('5+ of 7 in-band', maj_dec[(maj_dec.in_band==True)&(maj_dec.agrees_n>=5)])]:
    w = (sub.result=='W').sum(); l = (sub.result=='L').sum()
    u = sub.units.sum()
    print(f"  {lbl}: {w}-{l} ({w/(w+l):.1%}), {u:+.2f}u, ROI={u/len(sub):+.2%}")

# 4. Rebuild Official / Fliff-check from GATE files + fliff_prices + s2026.pkl
print("\n=== OFFICIAL / FLIFF-CHECK REBUILD FROM GATE FILES ===")
gfs = sorted(glob.glob('in/picks/2026*_GATE.csv'))
frows = []
for f in gfs:
    d = pd.read_csv(f)
    lid = os.path.basename(f).replace('_GATE.csv','').replace('_D_','_')
    d['list_id'] = lid
    frows.append(d)
FG = pd.concat(frows, ignore_index=True)
print("GATE status counts:", FG.status.value_counts(dropna=False).to_dict())
fc = FG[FG.status == 'Fliff check'].copy()
# deduplicate or check per-list
fc['actual'] = [s26_map.get((int(g), int(p)), np.nan) if pd.notna(g) and pd.notna(p) else np.nan for g, p in zip(fc.gameId, fc.nhl_id)]
fc['hit'] = np.where(fc.actual.notna(), np.where(fc.side=='OVER', fc.actual > fc.line, fc.actual < fc.line), np.nan)
fc['u_dk'] = np.where(fc.hit==1, np.where(fc.dk_price<0, 100/np.abs(fc.dk_price), fc.dk_price/100), np.where(fc.hit==0, -1.0, np.nan))
# Post-floor = >= 20261020_1513
fc_post = fc[fc.list_id >= '20261020_1513']
for lbl, sub in [('All GATE Fliff-check @ DK', fc), ('Post-floor GATE Fliff-check @ DK', fc_post), ('Post-floor in-band (>=-150) @ DK', fc_post[fc_post.dk_price >= -150])]:
    g = sub[sub.hit.notna()]
    w = int(g.hit.sum()); l = int((1-g.hit).sum())
    print(f"  {lbl}: total={len(sub)}, graded={len(g)}, {w}-{l} ({w/len(g):.1%}), {g.u_dk.sum():+.2f}u, ROI={g.u_dk.mean():+.2%}")

# 5. Check active shadow trackers (no-promo-under, 50% shrink, edge8) against s2026.pkl
print("\n=== ACTIVE SHADOW TRACKERS REBUILD VS s2026.pkl ===")
for name, path in [
    ('no-promo-under', '/workspace/tester1-review/enh1_promo_under/forward/tally.csv'),
    ('50% shrink', '/workspace/tester1-review/item4_overbias/challenger/forward/tally.csv'),
    ('edge8_band', 'in/shadow/edge8_band/tally.csv'),
]:
    t = pd.read_csv(path)
    # verify actuals
    mm = 0; chk = 0
    for r in t.itertuples():
        if pd.notna(getattr(r,'gameId',np.nan)) and pd.notna(getattr(r,'nhl_id',np.nan)):
            k = (int(r.gameId), int(r.nhl_id))
            if k in s26_map and pd.notna(r.actual):
                chk += 1
                if float(s26_map[k]) != float(r.actual): mm += 1
    print(f"  {name}: rows={len(t)}, dates={t['date'].min()}..{t['date'].max()}, checked={chk}, actual_mismatches={mm}")

# 6. Lineup & Data Drift
print("\n=== LINEUP & DATA DRIFT ===")
if 'lineup_source' in FG.columns:
    FG['date'] = FG['list_id'].str[:8]
    print("lineup_source overall:", FG['lineup_source'].value_counts(dropna=False).to_dict())
    ls_nov = FG[FG.date >= '20261116'].groupby(['date','lineup_source']).size().unstack(fill_value=0)
    print("lineup_source Nov 16-25:\n", ls_nov.to_string())
# League SOG per team-game over season
s26['gd'] = pd.to_datetime(s26['gameDate'])
tg_sog = s26.groupby(['gameId','team','gd'])['shots'].sum().reset_index()
print(f"s2026.pkl skater-summed SOG/team-game: overall={tg_sog.shots.mean():.2f} (n={len(tg_sog)} team-games)")
for lbl, a, b in [('Oct 1-31','2026-10-01','2026-10-31'), ('Nov 1-15','2026-11-01','2026-11-15'), ('Nov 16-25','2026-11-16','2026-11-25')]:
    sub = tg_sog[(tg_sog.gd >= a) & (tg_sog.gd <= b)]
    print(f"  {lbl}: {sub.shots.mean():.2f} SOG/team-game ({len(sub)} team-games)")
