import glob, os
import numpy as np, pandas as pd

s26 = pd.read_pickle('in/s2026.pkl')
print("s2026 cols:", s26.columns.tolist())
tcol = [c for c in s26.columns if 'team' in c.lower()][0]
s26['gd'] = pd.to_datetime(s26['gameDate'])
tg_sog = s26.groupby(['gameId', tcol, 'gd'])['shots'].sum().reset_index()
print(f"s2026.pkl skater-summed SOG/team-game: overall={tg_sog.shots.mean():.2f} (n={len(tg_sog)} team-games)")
for lbl, a, b in [('Oct 1-31','2026-10-01','2026-10-31'), ('Nov 1-15','2026-11-01','2026-11-15'), ('Nov 16-25','2026-11-16','2026-11-25')]:
    sub = tg_sog[(tg_sog.gd >= a) & (tg_sog.gd <= b)]
    print(f"  {lbl}: {sub.shots.mean():.2f} SOG/team-game ({len(sub)} team-games)")

# Compare with s2021-s2025 training average (read-only)
for yr in [2021, 2022, 2023, 2024, 2025]:
    df = pd.read_pickle(f'/workspace/nhl-sog/data/s{yr}.pkl')
    tc = [c for c in df.columns if 'team' in c.lower()][0]
    m = df.groupby(['gameId', tc])['shots'].sum().mean()
    print(f"  s{yr}.pkl: {m:.2f} SOG/team-game")

# Impact of 344 false VOID_dnp on Nov 19 & Nov 21
s26_map = dict(zip(zip(s26['gameId'].astype(int), s26['playerId'].astype(int)), s26['shots']))
print("\n=== IMPACT OF 344 FALSE VOID_dnp (NOV 19 & NOV 21) ===")
for dt in ['20261119','20261121']:
    d = pd.read_csv(f'in/graded/{dt}.csv')
    v = d[d.status == 'VOID_dnp'].copy()
    v['s26_act'] = [s26_map.get((int(g), int(p)), np.nan) if pd.notna(g) and pd.notna(p) else np.nan for g, p in zip(v.gameId, v.nhl_id)]
    has_c = v['nv_over_C'].notna()
    print(f"  {dt}: total={len(d)}, OK={(d.status=='OK').sum()}, VOID_dnp={len(v)}, played_in_s26={v.s26_act.notna().sum()}, of_which_have_C={(v.s26_act.notna() & has_c).sum()}")

# Fliff list offered & graded rebuild
print("\n=== FLIFF OFFERED REBUILD ===")
fl = sorted(glob.glob('in/fliff_prices/2026*.csv'))
FD = pd.concat([pd.read_csv(f) for f in fl], ignore_index=True)
off = FD[(FD.fliff_status == 'offered') & (FD.fliff_line_matches_list == True)].copy()
off['act'] = [s26_map.get((int(g), int(p)), np.nan) if pd.notna(g) and pd.notna(p) else np.nan for g, p in zip(off.gameId, off.nhl_id)]
off['hit'] = np.where(off.act.notna(), np.where(off.side=='OVER', off.act > off.line, off.act < off.line), np.nan)
off['u_fliff'] = np.where(off.hit==1, np.where(off.fliff_price<0, 100/np.abs(off.fliff_price), off.fliff_price/100), np.where(off.hit==0, -1.0, np.nan))
g = off[off.hit.notna()]
print(f"Fliff offered & matched line: total={len(off)}, graded={len(g)}, {int(g.hit.sum())}-{int((1-g.hit).sum())}, {g.u_fliff.sum():+.2f}u, ROI={g.u_fliff.mean():+.2%}, beats_shop_at={(off.beats_shop_at==True).sum()}")

# Check NHL pipeline wake_log + capture supervisor log
print("\n=== NHL PIPELINE LOGS ===")
print("wake_log tail:")
for l in open('/workspace/nhl-sog/wake_log.txt').read().splitlines()[-15:]:
    print(" ", l)
