# Tester1 independent rebuild of the NFL spread sidecar backtest (from raw nflverse + D lines).
import numpy as np, pandas as pd, math
S=pd.read_parquet('in/schedules.parquet')
FR={'OAK':'LV','SD':'LAC','STL':'LA'}
S['h']=S.home_team.replace(FR); S['a']=S.away_team.replace(FR)
S['neu']=S.location.astype(str).str.lower().eq('neutral')
S['gd']=pd.to_datetime(S.gameday)
LB,HL,RG=4,112.0,3.0
def fit(season,week):
    pr=S[S.result.notna()&(S.season>=season-LB)&((S.season<season)|((S.season==season)&(S.week<week)))]
    tg=S[(S.season==season)&(S.week==week)]
    asof=tg.gd.min() if len(tg) else pr.gd.max()+pd.Timedelta(days=7)
    teams=sorted(set(pr.h)|set(pr.a)); ix={t:i for i,t in enumerate(teams)}; n=len(teams)
    X=np.zeros((len(pr),n+1)); 
    hi=pr.h.map(ix).values; ai=pr.a.map(ix).values; r=np.arange(len(pr))
    X[r,hi]=1; X[r,ai]=-1; X[:,n]=(~pr.neu.values).astype(float)
    w=0.5**(np.maximum(0,(asof-pr.gd).dt.days.values)/HL)
    y=pr.result.values.astype(float)
    P=np.full(n+1,RG); P[n]=max(0.25,RG/4)
    b=np.linalg.solve((X*w[:,None]).T@X+np.diag(P),(X*w[:,None]).T@y)
    res=y-X@b
    sig=min(15,max(12,np.std(res,ddof=1))) if len(pr)>=200 else 13.5
    return {t:b[i] for t,i in ix.items()},b[n],sig
def am2p(a): return -a/(-a+100) if a<0 else 100/(a+100)
def pick(mu,sl,sig,ph,pa):
    if any(pd.isna(v) for v in (sl,ph,pa)): return None
    p=1-0.5*(1+math.erf((sl-mu)/sig/math.sqrt(2)))
    qh,qa=am2p(ph),am2p(pa); nh=qh/(qh+qa)
    eh=p-nh; ea=-eh
    side,e,pr,line=('home',eh,ph,-sl) if eh>=ea else ('away',ea,pa,sl)
    if e<0.05-1e-12: return ('floor',)
    if pr< -150: return ('band',)
    return (side,pr,line,e)
def grade(side,line,hs,as_,pr):
    m=(hs-as_) if side=='home' else (as_-hs); x=m+line
    if x>0: return 'W', (100/abs(pr) if pr<0 else pr/100)
    if x<0: return 'L',-1.0
    return 'P',0.0
cache={}
def F(s,w):
    if (s,w) not in cache: cache[(s,w)]=fit(s,w)
    return cache[(s,w)]
rows=[]
H=S[(S.season.between(2010,2025))&(S.game_type=='REG')&S.result.notna()]
for g in H.itertuples():
    R,hfa,sig=F(g.season,g.week)
    mu=R.get(g.h,0)-R.get(g.a,0)+(0 if g.neu else hfa)
    d=pick(mu,g.spread_line,sig,g.home_spread_odds,g.away_spread_odds)
    if d and len(d)==4:
        res,u=grade(d[0],d[2],g.home_score,g.away_score,d[1])
        rows.append(dict(period='hist',season=g.season,week=g.week,game_id=g.game_id,side=d[0],line=d[2],price=d[1],edge=d[3],res=res,u=u))
# 2026 research at D
sp=pd.read_csv('in/nfl_spread.csv'); h=sp[sp.side=='home']; a=sp[sp.side=='away']
gg=h.merge(a,on='event',suffixes=('_h','_a'))
kick=pd.to_datetime(gg.kickoff_utc_h,utc=True); dc=pd.to_datetime(gg.D_captured_utc_h,utc=True)
gg['dh']=(kick-dc).dt.total_seconds()/3600
gg['espn']=gg.event.astype(str)
S['espn']=S.espn.astype(str)
M=S[(S.season==2026)&S.week.between(4,11)].merge(gg,on='espn')
nst=0
for g in M.itertuples():
    if pd.isna(g.line_D_h): continue
    if not (3-1e-9<=g.dh<=12+1e-9): nst+=1; continue
    R,hfa,sig=F(2026,g.week)
    mu=R.get(g.h,0)-R.get(g.a,0)+(0 if g.neu else hfa)
    d=pick(mu,-g.line_D_h,sig,g.price_D_h,g.price_D_a)
    if d and len(d)==4:
        res,u=grade(d[0],d[2],g.home_score,g.away_score,d[1])
        rows.append(dict(period='r26',season=2026,week=g.week,game_id=g.game_id,side=d[0],line=d[2],price=d[1],edge=d[3],res=res,u=u))
D=pd.DataFrame(rows); D.to_csv('rebuilt_picks.csv',index=False)
def summ(x,l): print(l, f"{(x.res=='W').sum()}-{(x.res=='L').sum()}-{(x.res=='P').sum()}", round(x.u.sum(),2))
summ(D[(D.period=='hist')&(D.season<=2022)],'2010-22')
summ(D[(D.period=='hist')&(D.season>=2023)],'2023-25')
summ(D[D.period=='r26'],'2026 wk4-11'); print('stale skipped',nst,'research games',len(M))
