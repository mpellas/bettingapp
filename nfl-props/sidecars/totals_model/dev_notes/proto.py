import sys, math, itertools
sys.path.insert(0,'/workspace/nfl-props/sidecars/spread_model')
import numpy as np, pandas as pd
from common import load_schedules, am2p, novig, franchise
S=load_schedules()
S['indoor_row']=S['roof'].isin(['dome','closed'])
def stadium_indoor(s, season):
    p=s[(s.season<season)&s.roof.notna()]
    return p.groupby('stadium_id')['roof'].agg(lambda x: x.isin(['dome','closed','open']).mean()>0.5).to_dict()
IND={yr:stadium_indoor(S,yr) for yr in range(1999,2028)}
def indoor(r):
    d=IND[int(r.season)]
    if r.stadium_id in d: return float(d[r.stadium_id])
    return 1.0 if r.roof in ('dome','closed','open') else 0.0
S['indoor']=[indoor(r) for r in S.itertuples()]
def fit(season, week, lb, hl, ridge, use_ind, mode):
    m=S.total.notna()&S.home_score.notna()&(S.season>=season-lb)&((S.season<season)|((S.season==season)&(S.week<week)))
    P=S[m]
    tgt=S[(S.season==season)&(S.week==week)]
    asof=tgt.gameday.min()
    teams=sorted(set(P.home_fran)|set(P.away_fran)); ix={t:i for i,t in enumerate(teams)}; n=len(teams)
    w=0.5**(np.maximum(0,(asof-P.gameday).dt.days.values)/hl)
    if mode=='league':
        mu=np.average(P.total.values,weights=w); res=P.total.values-mu
        return dict(kind='league',mu=mu,sigma=np.std(res,ddof=1))
    # rows: team points. cols: intercept, off[n], def[n], home, indoor
    k=2*n+3
    X=np.zeros((2*len(P),k)); y=np.zeros(2*len(P)); ww=np.zeros(2*len(P))
    for j,r in enumerate(P.itertuples()):
        for s,(t,o,pts,home) in enumerate([(r.home_fran,r.away_fran,r.home_score,0.0 if r.neutral else 1.0),(r.away_fran,r.home_fran,r.away_score,0.0)]):
            i=2*j+s; X[i,0]=1; X[i,1+ix[t]]=1; X[i,1+n+ix[o]]=1; X[i,1+2*n]=home; X[i,2+2*n]=r.indoor if use_ind else 0; y[i]=pts; ww[i]=w[j]
    sw=np.sqrt(ww); Xw=X*sw[:,None]; yw=y*sw
    rd=np.full(k,float(ridge)); rd[0]=1e-6; rd[1+2*n]=0.25; rd[2+2*n]=0.25
    coef=np.linalg.solve(Xw.T@Xw+np.diag(rd),Xw.T@yw)
    pred=lambda h,a,neu,ind: 2*coef[0]+coef[1+ix.get(h,-10**9)] if False else None
    def ptot(h,a,neu,ind):
        o=lambda t: coef[1+ix[t]] if t in ix else 0.0
        d=lambda t: coef[1+n+ix[t]] if t in ix else 0.0
        return 2*coef[0]+o(h)+o(a)+d(h)+d(a)+(0 if neu else coef[1+2*n])+(coef[2+2*n]*ind if use_ind else 0)
    pt=np.array([ptot(r.home_fran,r.away_fran,r.neutral,r.indoor) for r in P.itertuples()])
    return dict(kind='ratings',ptot=ptot,sigma=float(np.std(P.total.values-pt,ddof=1)),coef_ind=coef[2+2*n],coef_home=coef[1+2*n])
def ncdf(z): return 0.5*(1+math.erf(z/math.sqrt(2)))
def run(lb,hl,ridge,use_ind,mode,s0,s1,shrink=1.0):
    G=S[S.season.between(s0,s1)&(S.game_type=='REG')&S.total.notna()&S.total_line.notna()]
    rows=[]
    for (se,wk),g in G.groupby(['season','week']):
        f=fit(se,wk,lb,hl,ridge,use_ind,mode)
        sig=min(16,max(12,f['sigma']))
        for r in g.itertuples():
            mu=f['mu'] if f['kind']=='league' else f['ptot'](r.home_fran,r.away_fran,r.neutral,r.indoor)
            mu=r.total_line+shrink*(mu-r.total_line)
            po=1-ncdf((r.total_line-mu)/sig)
            rows.append((se,wk,r.total,r.total_line,mu,po,r.over_odds,r.under_odds))
    return pd.DataFrame(rows,columns=['season','week','total','line','mu','p_over','oo','uo'])
def score(d,edge=0.05):
    out={}
    out['mae_model']=np.mean(abs(d.total-d.mu)); out['mae_line']=np.mean(abs(d.total-d.line))
    out['rmse_model']=np.sqrt(np.mean((d.total-d.mu)**2))
    nd=d[d.total!=d.line]; yo=(nd.total>nd.line).astype(float); p=nd.p_over.clip(1e-4,1-1e-4)
    out['brier']=np.mean((p-yo)**2); out['logloss']=-np.mean(yo*np.log(p)+(1-yo)*np.log(1-p))
    out['brier_50']=np.mean((0.5-yo)**2)
    nv=[novig(a,b)[0] if pd.notna(a) and pd.notna(b) else np.nan for a,b in zip(d.oo,d.uo)]
    d=d.assign(nv=nv)
    U=[];n=0;W=L=P_=0
    for r in d.itertuples():
        if np.isnan(r.nv): continue
        eo=r.p_over-r.nv; eu=(1-r.p_over)-(1-r.nv)
        side,e,pr=('o',eo,r.oo) if eo>=eu else ('u',eu,r.uo)
        if e<edge or pr< -150: continue
        if r.total==r.line: P_+=1; U.append(0); continue
        win=(r.total>r.line)==(side=='o')
        if win: W+=1; U.append(100/abs(pr) if pr<0 else pr/100)
        else: L+=1; U.append(-1)
    out['rec']=f'{W}-{L}-{P_}'; out['units']=round(sum(U),2); out['roi']=round(sum(U)/max(1,len(U)),4)
    return out
if __name__=='__main__':
    cfgs=[('league',4,112,3,False)]+[('ratings',lb,hl,rg,ui) for lb,hl,rg,ui in itertools.product([4],[56,112,224],[3,10],[False,True])]
    for c in cfgs:
        d=run(c[1],c[2],c[3],c[4],c[0],2010,2022)
        print(c, {k:(round(v,4) if isinstance(v,float) else v) for k,v in score(d).items()}, flush=True)
