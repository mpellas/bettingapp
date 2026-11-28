import os,sys,shutil,numpy as np,pandas as pd
T='/workspace/tester2-review/20261124_xcheck_extra/fwd_perturbed'; os.makedirs(T,exist_ok=True)
SRC='/workspace/nhl-sog/models_extra/data/forward'
sys.path.insert(0,'/workspace/nhl-sog/models_extra')
import grade_shadow as gs
_o=gs.pp_hold
def _safe(df):
    if not df.pp_missing.any(): return pd.Series(False,index=df.index)
    return _o(df)
gs.pp_hold=_safe
rng=np.random.default_rng(7)
CUT=pd.Timestamp('2026-11-23')
def pert(name,cols):
    d=pd.read_pickle(f'{SRC}/{name}')
    m=pd.to_datetime(d.gameDate)>=CUT
    for c in cols:
        if c in d.columns:
            v=pd.to_numeric(d[c],errors='coerce')
            d.loc[m,c]=(v[m]*0+rng.integers(0,60,m.sum())).astype(d[c].dtype if d[c].dtype!=object else float)
    d.to_pickle(f'{T}/{name}'); return m.sum()
print('skater rows',pert('skater_all.pkl',['points','goals','assists','shots','timeOnIcePerGame']))
print('goalie rows',pert('goalie_saves_dummy',[]) if False else pert('goalie_all.pkl',['saves','shotsAgainst','timeOnIce']))
print('team rows',pert('team_all.pkl',['goalsFor','goalsAgainst','shotsForPerGame','shotsAgainstPerGame']))
def run(fwd):
    gs.FWD=fwd
    import io,contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        s,h=gs.score_forward()
    return s,h
a,ha=run(SRC); b,hb=run(T)
k=['model','event','espn_id','line']
x=a.merge(b,on=k,how='outer',suffixes=('_a','_b'),indicator=True)
print('held',ha,hb); print(x._merge.value_counts())
both=x[x._merge=='both']
print('pick diff',(both.pick_a!=both.pick_b).sum(),' max |p_over diff|',(both.p_over_a-both.p_over_b).abs().max(),' edge diff',(both.pick_edge_a-both.pick_edge_b).abs().max())
print(a.groupby('model').size())
L=pd.read_csv('/workspace/nhl-sog/models_extra/shadow/forward_picks.csv',dtype={'event':str,'espn_id':str})
a['event']=a.event.astype(str);a['espn_id']=a.espn_id.astype(str)
y=L.merge(a,on=k,how='outer',suffixes=('_L','_a'),indicator=True)
print('ledger vs rescore',y._merge.value_counts().to_dict(),' pick diff',(y.pick_L!=y.pick_a).sum(),' price diff',(y.pick_price_L!=y.pick_price_a).sum())
