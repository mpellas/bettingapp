"""Paper tracker: overs knocked out by the slot veto (user asked Dec 28, 2026).
Reads graded/YYYYMMDD.csv (and today's picks/<date>_D.csv for pending rows).
Never changes the card, gates or models. Judge the veto on over hit rate vs no-vig
(also_failed_ev is kept as a column but is uninformative: ev_over <= 0 on every graded over)."""
import glob, os, re, sys, datetime as dt
import pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(H))
def payout(p): return p/100 if p > 0 else 100/abs(p)
rows = []
for f in sorted(glob.glob(f'{R}/graded/2026????.csv')):
    d = pd.read_csv(f); day = os.path.basename(f)[:8]
    v = d[d.slot_veto.astype(str).str.upper().eq('OVER')]
    for _, r in v.iterrows():
        st = str(r.get('status', ''))
        res = 'PENDING'
        if st == 'OK' and pd.notna(r.get('actual')):
            res = 'win' if r.actual > r.line else 'loss'
        elif st and st != 'nan' and st != 'OK': res = 'void'
        rows.append(dict(date=day, player=r.player, game=r.game, line=r.line, over_price=r.over,
            nv_over=r.nv_over, model_p=r.p_model_over, model_edge_pts=round((r.p_model_over-r.nv_over)*100, 1),
            ev_over=r.ev_over, also_failed_ev=bool(r.ev_over <= 0), slot=r.slot, opp_slot_ratio=r.opp_slot_ratio,
            actual=r.get('actual'), result=res,
            units=(payout(r.over) if res=='win' else (-1.0 if res=='loss' else 0.0))))
today = dt.datetime.now().strftime('%Y%m%d')
graded_days = {r['date'] for r in rows}
for f in sorted(glob.glob(f'{R}/picks/2026????_D.csv')):
    day = os.path.basename(f)[:8]
    if day in graded_days: continue
    d = pd.read_csv(f); v = d[d.slot_veto.astype(str).str.upper().eq('OVER')]
    for _, r in v.iterrows():
        rows.append(dict(date=day, player=r.player, game=r.game, line=r.line, over_price=r.over, nv_over=r.nv_over,
            model_p=r.p_model_over, model_edge_pts=round((r.p_model_over-r.nv_over)*100,1), ev_over=r.ev_over,
            also_failed_ev=bool(r.ev_over <= 0), slot=r.slot, opp_slot_ratio=r.opp_slot_ratio, actual=None,
            result='PENDING', units=0.0))
df = pd.DataFrame(rows); df.to_csv(f'{H}/vetoed_overs.csv', index=False)
def summ(x, label):
    g = x[x.result.isin(['win','loss'])]; w = (g.result=='win').sum(); l = (g.result=='loss').sum()
    imp = g.nv_over.mean()*100 if len(g) else float('nan')
    return f"{label}: {w}-{l} (n={len(g)}), over hit {100*w/max(len(g),1):.1f}% vs no-vig {imp:.1f}%, {g.units.sum():+.2f}u if bet over at DK"
out = ["Slot-veto overs (paper, not bets; veto is right when the over LOSES)",
       summ(df, "All vetoed overs"),
       summ(df[(df.model_p - df.nv_over) * 100 >= 5], "Model edge 5+ pts over no-vig"),
       f"Pending: {(df.result=='PENDING').sum()}  Void: {(df.result=='void').sum()}"]
open(f'{H}/summary.txt','w').write('\n'.join(out)+'\n'); print('\n'.join(out))
