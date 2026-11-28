# Independent rebuild of NFL track wk9-11 from raw D/C snapshots, prediction files and nflverse cache (Tester1, Nov 23 2026)
import pandas as pd, numpy as np, json, glob, sys
QL=np.linspace(0.01,0.99,99); QC=[f"q{i:02d}" for i in range(1,100)]
sch=pd.read_parquet('in/raw/schedules.parquet'); ps=pd.read_parquet('in/raw/player_stats_2026.parquet')
sc=pd.read_parquet('in/raw/snap_counts_2026.parquet')
STAT={'pass_yds':'passing_yards','rush_yds':'rushing_yards','rec_yds':'receiving_yards'}
NOW=pd.Timestamp.now(tz='UTC'); out={}; allrows=[]
for wk in (9,10,11):
    D=pd.read_csv(f'in/lines/snap_2026_wk{wk}_D.csv',dtype=str); C=pd.read_csv(f'in/lines/snap_2026_wk{wk}_C.csv',dtype=str)
    D['line']=D.line.astype(float); C['line']=C.line.astype(float)
    g=sch[(sch.season==2026)&(sch.week==wk)].copy(); g['espn']=g.espn.astype(str)
    g['kick']=pd.to_datetime(g.gameday+' '+g.gametime).dt.tz_localize('America/New_York').dt.tz_convert('UTC')
    ka=pd.to_datetime(D.groupby('event_id').kickoff_actual_utc.min(),utc=True)
    g['kick']=[min(k,ka[e]) if e in ka.index else k for k,e in zip(g.kick,g.espn)]
    g['final']=g.home_score.notna()
    x=D.merge(g[['espn','game_id','kick','final']],left_on='event_id',right_on='espn',how='left')
    Cv=C[C.void_reason.isna()]; cdup=C[C.void_reason.notna()][['espn_id','event_id','market']].drop_duplicates().assign(cdup=True)
    x=x.merge(Cv[['espn_id','event_id','market','line']].rename(columns={'line':'line_C'}),on=['espn_id','event_id','market'],how='left')
    x=x.merge(cdup,on=['espn_id','event_id','market'],how='left'); x['cdup']=x.cdup.fillna(False).astype(bool)
    P=[];PV=[]
    for m in sorted(glob.glob(f'in/predictions/2026_wk{wk:02d}/pregame_*.meta.json')):
        mm=json.load(open(m))
        if not str(mm.get('mode','')).startswith('snapshot'): continue
        cr=pd.Timestamp(mm['created_at_utc'])
        p=pd.read_parquet('in/predictions/'+mm['files'][0].split('predictions/')[1]).merge(g[['game_id','kick']],on='game_id')
        P.append(p[cr<p.kick].assign(created=cr))
        if mm.get('void_report'):
            v=pd.read_csv('in/predictions/'+mm['void_report'].split('predictions/')[1],dtype=str).merge(g[['espn','kick']],left_on='event_id',right_on='espn',how='left')
            PV.append(v[v.kick.isna()|(cr<v.kick)].assign(created=cr))
    P=pd.concat(P).sort_values('created').groupby(['player_id','game_id','market']).tail(1)
    x=x.merge(P[['player_id','game_id','market','in_model_universe','p_over_D','line_D','created']+QC].rename(columns={'line_D':'pl'}),on=['player_id','game_id','market'],how='left')
    if PV:
        V=pd.concat(PV).sort_values('created').groupby(['event_id','player_name','market']).tail(1)
        x=x.merge(V[['event_id','player_name','market','void_reason']].rename(columns={'void_reason':'pv'}),on=['event_id','player_name','market'],how='left')
    else: x['pv']=np.nan
    # actuals straight from nflverse player stats; snap-only players get 0 (name+team match to snap counts)
    s=ps[ps.week==wk]
    a=s.melt(id_vars=['player_id','game_id'],value_vars=list(STAT.values()),var_name='st',value_name='actual'); a['market']=a.st.map({v:k for k,v in STAT.items()})
    x=x.merge(a[['player_id','game_id','market','actual']],on=['player_id','game_id','market'],how='left')
    snp=sc[(sc.week==wk)&(sc.offense_snaps>0)]; snapkey=set(zip(snp.game_id,snp.player))
    nostat=x.actual.isna()&x.final.fillna(False).astype(bool)
    x.loc[nostat & np.array([(gid,n) in snapkey for gid,n in zip(x.game_id,x.player_name)]),'actual']=0.0
    assert len(x)==len(D)
    started=x.kick.notna()&(x.kick<=NOW); hp=x.q50.notna(); r=pd.Series(pd.NA,index=x.index,dtype=object)
    r[x.void_reason.notna()]=x.void_reason
    r[r.isna()&~hp&x.pv.notna()]=x.pv
    r[r.isna()&~hp]='no pregame prediction file created before kickoff'
    r[r.isna()&x.cdup]='duplicate_line at C'
    hasc=x.event_id.isin(Cv.event_id)
    r[r.isna()&started&hasc&x.line_C.isna()]='pulled_before_close'
    r[r.isna()&started&~hasc&x.line_C.isna()]='no closing snapshot C'
    r[r.isna()&x.final.fillna(False)&x.actual.isna()]='player inactive / DNP'
    x['reason']=r; x['void']=r.notna(); x['status']=np.where(x.void,'void',np.where(x.final.fillna(False),'settled','pending'))
    same=x.pl.notna()&np.isclose(x.pl.fillna(-1e9),x.line)
    pq=np.array([1-np.interp(L,q,QL,left=0,right=1) if np.isfinite(L) and np.isfinite(q).all() else np.nan for q,L in zip(x[QC].values.astype(float),x.line)])
    x['pm']=np.where(same&x.p_over_D.notna(),x.p_over_D,pq)
    x['side']=np.where(x.pm>0.5,'over',np.where(x.pm<0.5,'under',None))
    ins=hp&(x.in_model_universe==True)
    board=ins&(x.status=='settled')&(x.actual!=x.line)&x.actual.notna()
    x['hit']=np.where(board&x.side.notna(),np.where(x.side=='over',x.actual>x.line,x.actual<x.line),np.nan).astype(float)
    x['hit_under']=np.where(board,x.actual<x.line,np.nan).astype(float)
    x['week']=wk; allrows.append(x)
    out[wk]=dict(n_D=len(x),scored=int((x.status=='settled').sum()),void=int(x.void.sum()),pending=int((x.status=='pending').sum()),
                 reasons=x.loc[x.void,'reason'].str.slice(0,45).value_counts().to_dict(),
                 board_n=int(x.hit.notna().sum()),hits=int(np.nansum(x.hit)),under_hits=int(np.nansum(x.hit_under)),
                 oos=int((~x.void&hp&(x.in_model_universe==False)).sum()))
X=pd.concat(allrows); X.drop(columns=QC).to_csv('rebuilt_wk9_11.csv',index=False)
print(json.dumps(out,indent=1,default=str))
