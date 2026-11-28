import glob, os
import numpy as np, pandas as pd

s26 = pd.read_pickle('in/s2026.pkl')
s26_map = dict(zip(zip(s26['gameId'].astype(int), s26['playerId'].astype(int)), s26['shots']))

# 1. Active shadow trackers vs s2026.pkl
print("=== ACTIVE SHADOW TRACKERS VS s2026.pkl ===")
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

# 2. Check Fliff list from list_track.py / fliff_prices
print("\n=== FLIFF / OFFICIAL LISTS ===")
print("picks file patterns:", sorted(set('_'.join(os.path.basename(f).split('_')[2:]) for f in glob.glob('in/picks/2026*') if os.path.isfile(f)))[:15])
fl = sorted(glob.glob('in/fliff_prices/2026*.csv'))
fdfs = []
for f in fl:
    d = pd.read_csv(f); d['file'] = os.path.basename(f)
    fdfs.append(d)
if fdfs:
    FD = pd.concat(fdfs, ignore_index=True)
    print(f"fliff_prices total rows={len(FD)}, cols={FD.columns.tolist()}")
    if 'fliff_status' in FD.columns:
        print("fliff_status counts:", FD.fliff_status.value_counts(dropna=False).to_dict())
    if 'beats_shop_at' in FD.columns:
        print("beats_shop_at counts:", FD.beats_shop_at.value_counts(dropna=False).to_dict())

# 3. Lineup & Data Drift from GATE files
print("\n=== LINEUP & DATA DRIFT ===")
gfs = sorted(glob.glob('in/picks/2026*_GATE.csv'))
frows = []
for f in gfs:
    d = pd.read_csv(f)
    d['list_id'] = os.path.basename(f).replace('_GATE.csv','').replace('_D_','_')
    d['date'] = d['list_id'].str[:8]
    frows.append(d)
FG = pd.concat(frows, ignore_index=True)
if 'lineup_source' in FG.columns:
    print("lineup_source overall:", FG['lineup_source'].value_counts(dropna=False).to_dict())
    FG_nov = FG[FG.date >= '20261103']
    print(f"Since Nov 3 (n={len(FG_nov)} GATE rows): last_game_fallback={(FG_nov['lineup_source']=='last_game_fallback').mean():.1%}, dfo_fresh={(FG_nov['lineup_source']=='dfo_fresh').mean():.1%}")
    ls_nov = FG[FG.date >= '20261116'].groupby(['date','lineup_source'], dropna=False).size().unstack(fill_value=0)
    print("lineup_source Nov 16-25:\n", ls_nov.to_string())
print(f"GATE dk_listable_over={FG.dk_listable_over.sum()}, dk_listable_under={FG.dk_listable_under.sum()}, dk_listable={FG.dk_listable.sum()}")
print(f"GATE role_veto_over={FG.role_veto_over.sum()} ({FG.role_veto_over.mean():.1%}), role_veto_under={FG.role_veto_under.sum()} ({FG.role_veto_under.mean():.1%}), lineup_stale={FG.lineup_stale.astype(bool).sum()}")

# League SOG/team-game drift in s2026.pkl vs training s2021-s2025
s26['gd'] = pd.to_datetime(s26['gameDate'])
tg_sog = s26.groupby(['gameId','team','gd'])['shots'].sum().reset_index()
print(f"s2026.pkl skater-summed SOG/team-game: overall={tg_sog.shots.mean():.2f} (n={len(tg_sog)} team-games)")
for lbl, a, b in [('Oct 1-31','2026-10-01','2026-10-31'), ('Nov 1-15','2026-11-01','2026-11-15'), ('Nov 16-25','2026-11-16','2026-11-25')]:
    sub = tg_sog[(tg_sog.gd >= a) & (tg_sog.gd <= b)]
    print(f"  {lbl}: {sub.shots.mean():.2f} SOG/team-game ({len(sub)} team-games)")

# 4. Impact of the 344 false VOID_dnp rows on Nov 19 & Nov 21
print("\n=== IMPACT OF 344 FALSE VOID_dnp (NOV 19 & NOV 21) ===")
for dt in ['20261119','20261121']:
    d = pd.read_csv(f'in/graded/{dt}.csv')
    v = d[d.status == 'VOID_dnp'].copy()
    v['s26_act'] = [s26_map.get((int(g), int(p)), np.nan) if pd.notna(g) and pd.notna(p) else np.nan for g, p in zip(v.gameId, v.nhl_id)]
    has_c = v['nv_over_C'].notna()
    print(f"  {dt}: total={len(d)}, OK={(d.status=='OK').sum()}, VOID_dnp={len(v)}, played_in_s26={v.s26_act.notna().sum()}, of_which_have_C={(v.s26_act.notna() & has_c).sum()}")
