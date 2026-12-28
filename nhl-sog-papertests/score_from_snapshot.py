"""PAPER ONLY. Score paper challenger A (+ frozen model, read-only) on the D-snapshot SOG lines of games that the
window pass never scored (so picks/<date>_D.csv has no rows for them). Same logic/columns as run.py's challenger block.
Usage: python3 score_from_snapshot.py EVENT [EVENT...] [--out DIR]   (writes challenger_picks.csv in OUT unless --dry)"""
import sys,os,json,glob,unicodedata,re,pandas as pd,numpy as np
from scipy import stats
import lightgbm as lgb
HERE='/workspace/nhl-sog-papertests'; LIVE='/workspace/nhl-sog'; PT='America/Los_Angeles'
sys.path.insert(0,HERE); from chal_common import *
a=sys.argv[1:]; OUT=a[a.index('--out')+1] if '--out' in a else HERE; DRY='--dry' in a
evs=[x for x in a if x.isdigit()]
norm=lambda s:re.sub(r'[^a-z]','',unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().lower())
NOW=pd.Timestamp.now(tz='UTC'); nowpt=NOW.tz_convert(PT); stamp=nowpt.strftime('%Y-%m-%d %H:%M:%S PT')
CM=lgb.Booster(model_file=f'{HERE}/models/chal_A.txt'); CMETA=json.load(open(f'{HERE}/models/chal_A.json'))
FM_META=json.load(open(f'{LIVE}/models/model_c3ab760178.json')); FM=lgb.Booster(model_file=f'{LIVE}/models/model_c3ab760178.txt')
os.chdir(LIVE); hist=load(); os.chdir(HERE); hist=hist[hist.gameDate<nowpt.strftime('%Y-%m-%d')]
imp=lambda x:-float(x)/(-float(x)+100) if float(x)<0 else 100/(float(x)+100)
def latest_price(event):
    fs=sorted(glob.glob(f'{LIVE}/captures/*/archive/{event}_*.json'),key=os.path.getmtime)[::-1]
    for f in fs:
        d=json.load(open(f))
        if d.get('sog_lines'): return d,os.path.basename(f)
    return None,None
out=[]
for ev in evs:
    D=json.load(open(glob.glob(f'{LIVE}/captures/*/{ev}_D.json')[0]))
    start=pd.Timestamp(D['start_utc']); mins=(start-NOW).total_seconds()/60
    date=start.tz_convert(PT).strftime('%Y%m%d')
    gid=None
    # nhl game id from schedule feed
    for g in __import__('requests').get(f"https://api-web.nhle.com/v1/score/{start.tz_convert(PT).strftime('%Y-%m-%d')}",timeout=30).json().get('games',[]):
        if pd.Timestamp(g['startTimeUTC'])==start or g['startTimeUTC'][:16]==D['start_utc'][:16]:
            if g['homeTeam']['name']['default'] in D['home'] or D['home'].endswith(g['homeTeam']['name']['default']): gid=int(g['id']); home_ab=g['homeTeam']['abbrev']; away_ab=g['awayTeam']['abbrev']
    home_name=D['home'].split(' @ ')[-1]; away_name=D['away'].split(' @ ')[0] if ' @ ' in D['away'] else D['away']
    game=f"{away_name} at {home_name}"
    teamof={}
    for tname,lu in D.get('lineups',{}).items():
        ab=home_ab if tname==home_name else away_ab
        for p in lu.get('players',[]): teamof.setdefault(norm(p['name']),ab)
    cur,curf=latest_price(ev)
    curl={(int(x['nhl_id']) if x.get('nhl_id') else None,float(x['line'])):x for x in (cur or {}).get('sog_lines',[])}
    rows=D.get('sog_lines',[])
    syn=[];meta=[]
    for r in rows:
        pid=int(r['nhl_id']) if r.get('nhl_id') else None
        last=hist[hist.playerId==pid].tail(1) if pid else hist.iloc[0:0]
        if last.empty: print('no history',r['player']); continue
        team=teamof.get(norm(r['player'])) or last.teamAbbrev.iloc[0]
        if team not in (home_ab,away_ab): print('team unresolved',r['player'],team); continue
        h1=int(team==home_ab)
        syn.append(dict(playerId=pid,gameId=gid,gameDate=nowpt.strftime('%Y-%m-%d'),date=pd.Timestamp(nowpt.strftime('%Y-%m-%d')),teamAbbrev=team,opponentTeamAbbrev=away_ab if h1 else home_ab,home=h1,homeRoad='H' if h1 else 'R',D=int(last.D.iloc[0]),positionCode=last.positionCode.iloc[0],season=2026))
    S=pd.DataFrame(syn).drop_duplicates('playerId')
    X=add_pos(feats(pd.concat([hist,S],ignore_index=True))); X=X[(X.gameId==gid)&X.shots.isna()].set_index('playerId')
    X=X[~X.index.duplicated()]
    for r in rows:
        pid=int(r['nhl_id']) if r.get('nhl_id') else None
        if pid not in X.index: continue
        mu=float(CM.predict(X.loc[[pid],CMETA['features']])[0]); k=CMETA['k']
        pc=1-stats.nbinom.cdf(np.floor(float(r['line'])),k,k/(k+mu))
        muf=float(FM.predict(X.loc[[pid],FM_META['features']])[0]); kf=FM_META['k']
        pf=1-stats.nbinom.cdf(np.floor(float(r['line'])),kf,kf/(kf+muf))
        c=curl.get((pid,float(r['line']))); o,u=(str(c['over']),str(c['under'])) if c else (r['over'],r['under'])
        po,pu=imp(o),imp(u); nv=po/(po+pu)
        frozen_side='OVER' if pf>nv else 'UNDER'
        for side,edge,price in (('OVER',pc-nv,o),('UNDER',(1-pc)-(1-nv),u)):
            inband=-150<=float(price)<=110
            rec=dict(logged_pt=stamp,mins_to_drop=round(mins,1),date=date,gameId=gid,game=game,player=r['player'],nhl_id=pid,line=r['line'],side=side,dk_price=price,price_src=curf or 'D_snapshot',nv_over_now=round(nv,4),p_chal_over=round(pc,4),mu_chal=round(mu,3),edge_pts=round(edge*100,1),p_frozen_over=round(pf,4),frozen_side=frozen_side,live_pick='',opp_sa_pos_r20=round(float(X.loc[pid,'opp_sa_pos_r20']),2))
            rec['_qual']=bool(edge>=0.05 and inband)
            out.append(rec)
O=pd.DataFrame(out)
if len(O):
    pd.set_option('display.width',250); pd.set_option('display.max_rows',300)
    print(O[['game','player','line','side','dk_price','price_src','nv_over_now','p_chal_over','edge_pts','p_frozen_over','frozen_side','mins_to_drop','_qual']].sort_values(['game','player','line']).to_string())
Q=O[O._qual].drop(columns=['_qual']) if len(O) else O
print('qualifying challenger picks:',len(Q), 'stamp', stamp)
if not DRY and len(Q):
    p=f'{OUT}/challenger_picks.csv'
    if os.path.exists(p): Q=Q.reindex(columns=list(pd.read_csv(p,nrows=0).columns))
    Q.to_csv(p,mode='a',header=not os.path.exists(p),index=False); print('appended to',p)
