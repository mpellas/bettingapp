import pandas as pd, numpy as np
exec(open('rebuild.py').read().split('cache={}')[0])
D=pd.read_csv('rebuilt_picks.csv')
W=pd.read_csv('spread_model/backtest/walkforward_2010_2025.csv'); W=W[W.reason=='pick']
Rr=pd.read_csv('spread_model/backtest/research_2026_wk4_11.csv'); Rr=Rr[Rr.reason=='pick']
Y=pd.concat([W,Rr]); 
m=D.merge(Y[['game_id','pick_side','pick_line','pick_price','pick_result','units']],on='game_id',how='outer',indicator=True)
print(m._merge.value_counts().to_dict())
b=m[m._merge=='both']
print('side mismatch',(b.side!=b.pick_side).sum(),'line',(b.line!=b.pick_line).sum(),'price',(b.price!=b.pick_price).sum(),'units',(abs(b.u-b.units)>1e-3).sum())
# leakage: corrupt 2026 wk>=W results, ratings for (2026,W) must be unchanged
global S
S0=S.copy(); bad=0
for w in range(4,13):
    S=S0.copy(); r1=fit(2026,w)
    S.loc[(S.season==2026)&(S.week>=w),'result']=99.0
    r2=fit(2026,w)
    bad+= max(abs(r1[0][k]-r2[0][k]) for k in r1[0])>1e-9 or abs(r1[1]-r2[1])>1e-9 or abs(r1[2]-r2[2])>1e-9
S=S0
print('leak weeks failing',bad)
# D timing vs nflverse true kickoff (gametime is ET)
sp=pd.read_csv('in/nfl_spread.csv'); h=sp[sp.side=='home'].copy(); h['espn']=h.event.astype(str)
S['espn']=S.espn.astype(str)
x=S[(S.season==2026)].merge(h,on='espn')
x['true_k']=pd.to_datetime(x.gameday.astype(str)+' '+x.gametime).dt.tz_localize('America/New_York').dt.tz_convert('UTC')
x['rep_k']=pd.to_datetime(x.kickoff_utc,utc=True); x['dcap']=pd.to_datetime(x.D_captured_utc,utc=True)
x['dh_true']=(x.true_k-x.dcap).dt.total_seconds()/3600
pk=x[x.game_id.isin(Rr.game_id)]
print('picks',len(pk),'kick mismatch',(abs((pk.true_k-pk.rep_k).dt.total_seconds())>60).sum(),'D <3h true',(pk.dh_true<3).sum(),'D >12h true',(pk.dh_true>12).sum(), 'dh range',pk.dh_true.min().round(2),pk.dh_true.max().round(2))
allm=x[(abs((x.true_k-x.rep_k).dt.total_seconds())>60)]
print(allm[['game_id','kickoff_utc','true_k','D_captured_utc']].to_string())
