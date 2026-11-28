import glob, os
import numpy as np, pandas as pd

s26 = pd.read_pickle('in/s2026.pkl')
s26_map = dict(zip(zip(s26['gameId'].astype(int), s26['playerId'].astype(int)), s26['shots']))

# 1. Inspect the 15 majority mismatches vs s2026.pkl
print("=== 15 MAJORITY MISMATCHES VS s2026.pkl ===")
maj = pd.read_csv('in/majority/graded_sides.csv')
maj_dec = maj[maj.result.isin(['W','L'])].copy()
mrows = []
for r in maj_dec.itertuples():
    k = (int(r.gameId), int(r.nhl_id))
    act = float(s26_map[k])
    exp = 'W' if ((r.side=='OVER' and act>r.line) or (r.side=='UNDER' and act<r.line)) else 'L'
    if act != r.actual or exp != r.result:
        mrows.append(dict(date=r.date, game=r.game, player=r.player, side=r.side, line=r.line, csv_act=r.actual, s26_act=act, csv_res=r.result, s26_res=exp, flipped=(exp!=r.result), price=r.price))
mdf = pd.DataFrame(mrows)
print(mdf.to_string(index=False))
print(f"Total actual diffs: {len(mdf)}, W/L flips: {mdf.flipped.sum()}")

# 2. Check GATE columns and Fliff-check / official rebuild
print("\n=== GATE & FLIFF-CHECK REBUILD ===")
gfs = sorted(glob.glob('in/picks/2026*_GATE.csv'))
print("Sample GATE cols:", pd.read_csv(gfs[-1]).columns.tolist())
frows = []
for f in gfs:
    d = pd.read_csv(f)
    d['list_id'] = os.path.basename(f).replace('_GATE.csv','').replace('_D_','_')
    d['date'] = d['list_id'].str[:8]
    frows.append(d)
FG = pd.concat(frows, ignore_index=True)
st_col = 'status' if 'status' in FG.columns else ('list_status' if 'list_status' in FG.columns else 'decision')
print(f"Using status col={st_col}:", FG[st_col].value_counts(dropna=False).to_dict())

# Also inspect how grade_report.py computes Fliff list & official list
fp_files = sorted(glob.glob('in/fliff_prices/*.csv'))
print(f"fliff_prices files: {len(fp_files)}, latest={os.path.basename(fp_files[-1]) if fp_files else None}")

# Check Fliff-check rows in GATE
fc = FG[FG[st_col].astype(str).str.contains('Fliff', case=False, na=False)].copy()
fc['actual'] = [s26_map.get((int(g), int(p)), np.nan) if pd.notna(g) and pd.notna(p) else np.nan for g, p in zip(fc.gameId, fc.nhl_id)]
fc['hit'] = np.where(fc.actual.notna(), np.where(fc.side=='OVER', fc.actual > fc.line, fc.actual < fc.line), np.nan)
pcol = 'dk_price' if 'dk_price' in fc.columns else 'price'
fc['u_dk'] = np.where(fc.hit==1, np.where(fc[pcol]<0, 100/np.abs(fc[pcol]), fc[pcol]/100), np.where(fc.hit==0, -1.0, np.nan))
for lbl, sub in [('All GATE Fliff-check @ DK', fc), ('Post-floor (>=20261020_1513) @ DK', fc[fc.list_id >= '20261020_1513']), ('Post-floor in-band (>=-150) @ DK', fc[(fc.list_id >= '20261020_1513') & (fc[pcol] >= -150)])]:
    g = sub[sub.hit.notna()]
    w = int(g.hit.sum()); l = int((1-g.hit).sum())
    print(f"  {lbl}: total={len(sub)}, graded={len(g)}, ungraded={len(sub)-len(g)}, {w}-{l} ({w/len(g):.1%}), {g.u_dk.sum():+.2f}u, ROI={g.u_dk.mean():+.2%}")

# 3. Active shadow trackers vs s2026.pkl
print("\n=== ACTIVE SHADOW TRACKERS VS s2026.pkl ===")
for name, path in [
    ('no-promo-under', '/workspace/tester1-review/enh1_promo_under/forward/tally.csv'),
    ('50% shrink', '/workspace/tester1-review/item4_overbias/challenger/forward/tally.csv'),
    ('edge8_band', 'in/shadow/edge8_band/tally.csv'),
]:
    t = pd.read_csv(path)
    mm = 0; flips = 0; chk = 0
    for r in t.itertuples():
        gid = getattr(r, 'gameId', np.nan); pid = getattr(r, 'nhl_id', np.nan)
        if pd.notna(gid) and pd.notna(pid) and pd.notna(r.actual):
            k = (int(gid), int(pid))
            if k in s26_map:
                chk += 1
                act = float(s26_map[k])
                if act != float(r.actual):
                    mm += 1
                    exp = 'W' if ((r.side=='OVER' and act>r.line) or (r.side=='UNDER' and act<r.line)) else 'L'
                    if exp != r.result: flips += 1
    print(f"  {name}: rows={len(t)}, dates={t['date'].min()}..{t['date'].max()}, checked={chk}, actual_diffs={mm}, WL_flips={flips}")

# 4. Lineup & Data Drift
print("\n=== LINEUP & DATA DRIFT ===")
if 'lineup_source' in FG.columns:
    print("lineup_source overall:", FG['lineup_source'].value_counts(dropna=False).to_dict())
    ls_nov = FG[FG.date >= '20261116'].groupby(['date','lineup_source'], dropna=False).size().unstack(fill_value=0)
    print("lineup_source Nov 16-25:\n", ls_nov.to_string())
    # Also fallback share by week
    FG_nov = FG[FG.date >= '20261103']
    fb = (FG_nov['lineup_source'] == 'last_game_fallback').mean()
    print(f"Since Nov 3 (n={len(FG_nov)} GATE rows): last_game_fallback share = {fb:.1%}")
s26['gd'] = pd.to_datetime(s26['gameDate'])
tg_sog = s26.groupby(['gameId','team','gd'])['shots'].sum().reset_index()
print(f"s2026.pkl skater-summed SOG/team-game: overall={tg_sog.shots.mean():.2f} (n={len(tg_sog)} team-games)")
for lbl, a, b in [('Oct 1-31','2026-10-01','2026-10-31'), ('Nov 1-15','2026-11-01','2026-11-15'), ('Nov 16-25','2026-11-16','2026-11-25')]:
    sub = tg_sog[(tg_sog.gd >= a) & (tg_sog.gd <= b)]
    print(f"  {lbl}: {sub.shots.mean():.2f} SOG/team-game ({len(sub)} team-games)")
