import hashlib, json, glob, os
import numpy as np, pandas as pd

print("=== 1. FREEZE / HASH INTEGRITY ===")
cur = open('in/models/CURRENT').read().strip()
meta = json.load(open(f'in/models/model_{cur}.json'))
txt = open(f'in/models/model_{cur}.txt').read()
h = hashlib.sha256(txt.encode()).hexdigest()[:10]
print(f"CURRENT={cur}, computed_sha256[:10]={h}, match={cur==h==meta['hash']}, k={meta['k']:.4f}, trained_through={meta['trained_through']}, rows={meta['rows']}, n_feats={len(meta['features'])}")

print("\n=== 2. DATA FRESHNESS & CAPTURE/GRADING HEALTH THROUGH NOV 25 ===")
s26 = pd.read_pickle('in/s2026.pkl')
s26_live = pd.read_pickle('in/shadow/s2026_live.pkl')
tg = pd.read_pickle('in/challenger/team_games.pkl')
print(f"data/s2026.pkl: rows={len(s26)}, games={s26.gameId.nunique()}, date_range={s26["gameDate"].min()} .. {s26["gameDate"].max()}")
print(f"shadow/s2026_live.pkl: rows={len(s26_live)}, games={s26_live.gameId.nunique()}, date_range={s26_live["gameDate"].min()} .. {s26_live["gameDate"].max()}")
tg_dcol = [c for c in tg.columns if 'date' in c.lower()][0]
print(f"challenger/team_games.pkl: rows={len(tg)}, date_range={tg[tg_dcol].min()} .. {tg[tg_dcol].max()}")

# Graded files vs captures vs picks
gfiles = sorted(glob.glob('in/graded/2026*.csv'))
gdates = [os.path.basename(f).replace('.csv','') for f in gfiles]
cap_dates = sorted([os.path.basename(d) for d in glob.glob('/workspace/nhl-sog/captures/2026*')])
pick_dates = sorted(set(os.path.basename(f)[:8] for f in glob.glob('in/picks/2026*_D_*.csv')))
print(f"graded dates: {len(gdates)} ({gdates[0]}..{gdates[-1]})")
print(f"pick dates: {len(pick_dates)} ({pick_dates[0]}..{pick_dates[-1]})")
print(f"cap dates: {len(cap_dates)} ({cap_dates[0]}..{cap_dates[-1]})")
print("picks not in graded:", sorted(set(pick_dates) - set(gdates)))
print("graded not in picks:", sorted(set(gdates) - set(pick_dates)))

# Load all graded/*.csv
dfs = []
for f in gfiles:
    d = pd.read_csv(f)
    d['slate_date'] = os.path.basename(f).replace('.csv','')
    dfs.append(d)
G = pd.concat(dfs, ignore_index=True)
print(f"graded total rows={len(G)}, status counts={G.status.value_counts(dropna=False).to_dict()}")
# Check last 10 dates status breakdown
rec = G[G.slate_date >= '20261116'].groupby(['slate_date','status']).size().unstack(fill_value=0)
print("Recent graded status (Nov 16-25):\n", rec.to_string())

print("\n=== 3. FORWARD CALIBRATION / HIT RATE / CLV / UNITS ===")
ok = G[G.status == 'OK'].copy()
print(f"OK rows={len(ok)}, unique games={ok.gameId.nunique() if 'gameId' in ok else ok.event_id.nunique()}")
print("OK columns:", ok.columns.tolist())

# Calibration of champion model (p_over / p_lean vs actual hit)
if 'actual' in ok.columns:
    ok['hit_over'] = (ok['actual'] > ok['line']).astype(float)
    # Check p_over column
    pcol = 'p_over' if 'p_over' in ok.columns else [c for c in ok.columns if 'p_over' in c or 'p_model' in c][0]
    nvcol = 'nv_over' if 'nv_over' in ok.columns else [c for c in ok.columns if 'nv' in c][0]
    p = ok[pcol].clip(1e-6, 1-1e-6)
    nv = ok[nvcol].clip(1e-6, 1-1e-6)
    y = ok['hit_over']
    ll_m = -(y*np.log(p) + (1-y)*np.log(1-p)).mean()
    ll_nv = -(y*np.log(nv) + (1-y)*np.log(1-nv)).mean()
    brier_m = ((p - y)**2).mean()
    brier_nv = ((nv - y)**2).mean()
    print(f"All OK ({len(ok)}): mean(p_model_over)={p.mean():.4f} vs actual_over={y.mean():.4f} (over-bias={p.mean()-y.mean():+.4f}); mean(nv_over)={nv.mean():.4f} (nv-bias={nv.mean()-y.mean():+.4f})")
    print(f"Log-loss: model={ll_m:.4f} vs DK_nv={ll_nv:.4f} (diff={ll_m-ll_nv:+.4f}); Brier: model={brier_m:.4f} vs DK_nv={brier_nv:.4f}")
    # Over vs Under lean split
    ok['lean_side'] = np.where(ok[pcol] > ok[nvcol], 'OVER', 'UNDER')
    ok['lean_p'] = np.where(ok.lean_side=='OVER', ok[pcol], 1-ok[pcol])
    ok['lean_nv'] = np.where(ok.lean_side=='OVER', ok[nvcol], 1-ok[nvcol])
    ok['lean_edge'] = ok['lean_p'] - ok['lean_nv']
    ok['lean_hit'] = np.where(ok.lean_side=='OVER', y, 1-y)
    # z-CLV
    zcol = [c for c in ok.columns if 'z_clv' in c or 'zclv' in c or 'clv' in c]
    print("CLV cols:", zcol)
    if 'z_clv' in ok.columns:
        zc = ok['z_clv'].dropna()
        print(f"All OK z_clv (n={len(zc)}): mean={zc.mean():+.4f}, moved_for={(zc>0).mean():.1%}, against={(zc<0).mean():.1%}")
        for sd in ['OVER','UNDER']:
            sub = ok[ok.lean_side==sd]
            print(f"  Lean {sd} (n={len(sub)}): hit={sub.lean_hit.mean():.3f} vs nv={sub.lean_nv.mean():.3f}, model_p={sub.lean_p.mean():.3f}, z_clv={sub.z_clv.mean():+.4f}")
    # Edge >= 1pt, >= 5pt
    for thr in [0.01, 0.05]:
        sub = ok[ok.lean_edge >= thr]
        if 'lean_price' in sub.columns or ('over_price' in sub.columns and 'under_price' in sub.columns):
            pr = np.where(sub.lean_side=='OVER', sub.over_price, sub.under_price) if 'over_price' in sub.columns else sub.lean_price
            u = np.where(sub.lean_hit==1, np.where(pr<0, 100/np.abs(pr), pr/100), -1.0)
            print(f"  Model-only edge>={int(thr*100)}pt (n={len(sub)}): {int(sub.lean_hit.sum())}-{int((1-sub.lean_hit).sum())}, units={u.sum():+.2f}u, ROI={u.mean():+.2%}, z_clv={sub.z_clv.mean():+.4f}")

# Calibration by quintile of p_over
ok['bin'] = pd.qcut(ok[pcol], 5, duplicates='drop')
cal = ok.groupby('bin', observed=False).agg(n=('hit_over','size'), p_mod=(pcol,'mean'), p_nv=(nvcol,'mean'), actual=('hit_over','mean'))
cal['mod_bias'] = cal['p_mod'] - cal['actual']
print("Calibration quintiles (p_over):\n", cal.round(4).to_string())
