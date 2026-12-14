"""Tester2 independent rebuild of Yinzer's REBUILT puckline picks. Read-only on project files. Paper only."""
import os, glob, json, hashlib, math, urllib.request, time
import numpy as np, pandas as pd, lightgbm as lgb
R='/mnt/bot/workspace/nhl-sog'; PL=R+'/models_extra/puckline'
# 1 frozen check + identical to original models
for ln in open(PL+'/FROZEN.sha1'):
    if ln.strip() and not ln.startswith('#'):
        h,fn=ln.split(); assert hashlib.sha1(open(f'{PL}/{fn}','rb').read()).hexdigest()==h, fn
for fn in ['puckline_home.txt','puckline_away.txt']:
    assert open(f'{PL}/{fn}','rb').read()==open(f'{R}/models_extra/models/{fn}','rb').read(), fn
feats=json.load(open(PL+'/features.json'))['features']
mh=lgb.Booster(model_file=PL+'/puckline_home.txt'); ma=lgb.Booster(model_file=PL+'/puckline_away.txt')
# 2 own features, strictly prior games, per team across seasons
t=pd.read_pickle(R+'/models_extra/data/forward/team_all.pkl').copy()
t['date']=pd.to_datetime(t.gameDate)
C=['goalsFor','goalsAgainst','shotsForPerGame','shotsAgainstPerGame']
for c in C: t[c]=pd.to_numeric(t[c],errors='coerce')
t=t.dropna(subset=['goalsFor','goalsAgainst','gameId','teamAbbrev','date']).drop_duplicates(['gameId','teamAbbrev'])
rows=[]
for tm,g in t.sort_values(['date','gameId']).groupby('teamAbbrev'):
    g=g.reset_index(drop=True); prev=None
    for i,r in g.iterrows():
        past=g.iloc[:i]; f=dict(gameId=r.gameId,team=tm,hr=r.homeRoad,date=r.date,gf=r.goalsFor,ga=r.goalsAgainst)
        f['rest']=min((r.date-prev).days,10) if prev is not None else np.nan; f['b2b']=int(f['rest']==1); prev=r.date
        for c in C:
            v=past[c].values
            for w in (5,10,20): f[f'{c}_r{w}']=v[-w:].mean() if len(v) else np.nan
            f[f'{c}_car']=v.mean() if len(v) else np.nan
        f['n_prior']=len(past); rows.append(f)
F=pd.DataFrame(rows)
H=F[F.hr=='H'].add_prefix('h_').rename(columns={'h_gameId':'gameId'}); A=F[F.hr=='R'].add_prefix('a_').rename(columns={'a_gameId':'gameId'})
G=H.merge(A,on='gameId'); G=G[G.h_date>='2026-11-23']
G['mu_h']=mh.predict(G[feats]); G['mu_a']=ma.predict(G[feats])
def pm(x,y):  # P(X-Y>=2), X~Pois(x), Y~Pois(y)
    k=np.arange(0,31); px=np.exp(-x)*x**k/np.array([math.factorial(i) for i in k]); py=np.exp(-y)*y**k/np.array([math.factorial(i) for i in k])
    return sum(px[i]*py[j] for i in k for j in k if i-j>=2)
G['p_hm']=[pm(a,b) for a,b in zip(G.mu_h,G.mu_a)]; G['p_am']=[pm(b,a) for a,b in zip(G.mu_h,G.mu_a)]
G['key']=G.h_date.dt.strftime('%Y-%m-%d')+'|'+G.h_team
# 3 raw captures: latest D snapshot 150-210 min out, before start
def am2p(a): a=float(a); return -a/(-a+100) if a<0 else 100/(a+100)
def units(p,res): return (100/-p if p<0 else p/100) if res=='win' else (-1.0 if res=='loss' else 0.0)
def box(gid):
    f=f'box_{gid}.json'
    if not os.path.exists(f):
        open(f,'w').write(urllib.request.urlopen(urllib.request.Request(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore',headers={'User-Agent':'Mozilla/5.0'})).read().decode()); time.sleep(0.2)
    return json.load(open(f))
snaps={}
for f in glob.glob(R+'/captures/2026*/gamelines/*.json'):
    try: s=json.load(open(f))
    except Exception: continue
    if s.get('tag')!='D': continue
    st=pd.to_datetime(s['start_utc']); cu=pd.to_datetime(s['captured_utc']); m=(st-cu).total_seconds()/60
    if st< pd.Timestamp('2026-11-23T10:00Z') or not (150<=m<=210): continue
    if s['event'] not in snaps or cu>pd.to_datetime(snaps[s['event']]['captured_utc']): snaps[s['event']]=s
out=[]; stats=dict(games=len(snaps),nopair=0,nomodel=0,nopick=0,picks=0)
for ev,s in sorted(snaps.items()):
    pl=s.get('puckline') or {}; h,a=pl.get('home') or {},pl.get('away') or {}
    if None in (h.get('american'),a.get('american'),h.get('line'),a.get('line')) or abs(h['line'])!=1.5 or h['line']!=-a['line']:
        stats['nopair']+=1; continue
    st=pd.to_datetime(s['start_utc']).tz_convert('America/New_York').strftime('%Y-%m-%d')
    k=st+'|'+{'NJ':'NJD','SJ':'SJS','TB':'TBL','LA':'LAK'}.get(s['home_abbr'],s['home_abbr']); g=G[G.key==k]
    if g.empty:  # abbr mismatch fallback (ESPN vs NHL)
        stats['nomodel']+=1; out.append(dict(event=ev,game=s['name'],note='NO MODEL ROW '+k)); continue
    g=g.iloc[0]
    if g.h_n_prior<5 or g.a_n_prior<5: stats['nomodel']+=1; continue
    ih,ia=am2p(h['american']),am2p(a['american']); nh,na=ih/(ih+ia),ia/(ih+ia)
    mp_h=g.p_hm if h['line']==-1.5 else 1-g.p_am; mp_a=g.p_am if a['line']==-1.5 else 1-g.p_hm
    c=[(e,sd,ln,pr,mp,nv) for sd,ln,pr,mp,nv in (('home',h['line'],h['american'],mp_h,nh),('away',a['line'],a['american'],mp_a,na)) for e in [mp-nv] if e>=0.05 and pr>=-150]
    if not c: stats['nopick']+=1; continue
    e,sd,ln,pr,mp,nv=max(c); b=box(int(g.gameId)); hs,as_=b['homeTeam']['score'],b['awayTeam']['score']
    mg=(hs-as_) if sd=='home' else (as_-hs); res='win' if mg+ln>0 else 'loss'
    out.append(dict(event=ev,game=s['name'],D_captured_utc=s['captured_utc'],side=sd,team=s[sd+'_abbr'],line=ln,price=pr,model_p=round(mp,4),nv_p=round(nv,4),edge=round(e,4),nhl_score=f'{as_}-{hs}',result=res,units=round(units(pr,res),4)))
o=pd.DataFrame(out); o.to_csv('t2_picks.csv',index=False); print(stats); print(o.to_string())
p=o[o.result.notna()] if 'result' in o else o
print('record',(p.result=='win').sum(),'-',(p.result=='loss').sum(),round(p.units.sum(),2))
# calibration: all priced games, +1.5 side
cal=[]
for ev,s in snaps.items():
    pl=s['puckline']; h,a=pl['home'],pl['away']
    k=pd.to_datetime(s['start_utc']).tz_convert('America/New_York').strftime('%Y-%m-%d')+'|'+{'NJ':'NJD','SJ':'SJS','TB':'TBL','LA':'LAK'}.get(s['home_abbr'],s['home_abbr'])
    g=G[G.key==k]
    if g.empty: continue
    g=g.iloc[0]; ih,ia=am2p(h['american']),am2p(a['american'])
    dog='home' if h['line']==1.5 else 'away'
    nv=(ih if dog=='home' else ia)/(ih+ia); mp=(1-g.p_am) if dog=='home' else (1-g.p_hm)
    b=box(int(g.gameId)); mg=b['homeTeam']['score']-b['awayTeam']['score']; mg= mg if dog=='home' else -mg
    cal.append(dict(nv=nv,mp=mp,hit=int(mg>=-1),fin=b.get('gameState') in ('OFF','FINAL')))
c=pd.DataFrame(cal); c=c[c.fin]
print('final games',len(c),'mean market no-vig +1.5',round(c.nv.mean(),3),'mean model',round(c.mp.mean(),3),'actual cover',round(c.hit.mean(),3))
