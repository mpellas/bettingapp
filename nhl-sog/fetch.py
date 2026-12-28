import requests,pandas as pd,datetime as dt,time,sys,os,re,html,collections,concurrent.futures as cf
# 2026-12-17: api.nhle.com/stats/rest/en/skater/{summary,timeonice,realtime} now return HTTP 400 "Unsupported request",
# so rows are rebuilt from api-web.nhle.com (schedule, gamecenter boxscore + play-by-play) plus the official NHL
# Time On Ice HTML reports (PP/SH TOI). Verified identical (all 14 columns, 19,655 rows, 546 games) to the stats-API
# data/s2026.pkl through 2026-12-15. Current season is refreshed incrementally: existing rows are kept and only
# completed games missing from the file are added.
WEB='https://api-web.nhle.com/v1'
REP={'summary':['shots','timeOnIcePerGame','positionCode','teamAbbrev','opponentTeamAbbrev','homeRoad','gameDate','skaterFullName'],
     'timeonice':['ppTimeOnIce','shTimeOnIce'],'realtime':['totalShotAttempts']}
SEAS={2021:('2021-10-01','2022-05-01'),2022:('2022-10-01','2023-04-20'),2023:('2023-10-01','2024-04-20'),2024:('2024-10-01','2025-04-20'),2025:('2025-10-01','2026-04-20'),2026:('2026-09-01',dt.date.today().isoformat())}  # current season: Sep 1 (2026-27 opened Sep 29; was Oct 1 -> Sep 29-30 games missing, fixed 2026-10-17) through today, completed games only (was yesterday, so same-night finals waited a day; 2026-12-17). Was hard-coded '2026-10-11' -> inputs stale Oct 11-16 (fixed 2026-10-17, approved)
COLS=['playerId','gameId','shots','timeOnIcePerGame','positionCode','teamAbbrev','opponentTeamAbbrev','homeRoad','gameDate','skaterFullName','ppTimeOnIce','shTimeOnIce','totalShotAttempts','season']
def getj(u,text=False):
    for t in range(4):
        try:
            r=requests.get(u,timeout=60); r.raise_for_status(); return r.text if text else r.json()
        except Exception:
            if t==3: raise
            time.sleep(3)
def mmss(t):
    m,s=t.split(':'); return int(m)*60+int(s)
def schedule(a,b):
    """completed regular-season games with a <= NHL game date <= b (same api-web weekly schedule as check_gaps.py)"""
    rows,d=[],dt.date.fromisoformat(a); end=dt.date.fromisoformat(b)
    while d<=end:
        for wk in getj(f'{WEB}/schedule/{d.isoformat()}').get('gameWeek',[]):
            for x in wk.get('games',[]):
                if x.get('gameType')==2 and a<=wk['date']<=b and x.get('gameState') in ('OFF','FINAL') and x.get('gameScheduleState')=='OK':
                    rows.append((wk['date'],int(x['id'])))
        d+=dt.timedelta(7)
    return sorted(set(rows))
def toi_report(season_lbl,gid,side):
    """official Time On Ice report (TH = home, TV = away): sweater number -> PP/SH TOI seconds"""
    s=getj(f'https://www.nhl.com/scores/htmlreports/{season_lbl}/{side}{str(gid)[4:]}.HTM',text=True)
    out={}
    for b in re.split(r'<td[^>]*class="playerHeading[^"]*"[^>]*>',s)[1:]:
        m=re.match(r'(\d+)\s+(.*)',html.unescape(re.sub(r'<[^>]+>','',b.split('</td>')[0])).strip())
        tb=b.split('>TOT<',1)
        if not m or len(tb)<2: continue
        c=[html.unescape(re.sub(r'<[^>]+>','',x)).strip() for x in re.findall(r'<td[^>]*>(.*?)</td>',tb[1].split('</tr>')[0],re.S)]
        out[int(m.group(1))]=dict(pp=mmss(c[4]),sh=mmss(c[5]))  # cells: shifts, avg, toi, ev, pp, sh
    return out
NAMES={}
def full_name(pid,roster):
    if pid in NAMES: return NAMES[pid]
    try:
        j=getj(f'{WEB}/player/{pid}/landing'); return j['firstName']['default']+' '+j['lastName']['default']
    except Exception:
        r=roster.get(pid); return (r['firstName']['default']+' '+r['lastName']['default']) if r else ''
def game_rows(gid,season):
    box=getj(f'{WEB}/gamecenter/{gid}/boxscore'); pb=getj(f'{WEB}/gamecenter/{gid}/play-by-play')
    if box.get('gameState') not in ('OFF','FINAL'): raise RuntimeError(f'game {gid} not final ({box.get("gameState")})')
    home=box['homeTeam']; away=box['awayTeam']
    roster={r['playerId']:r for r in pb['rosterSpots']}
    swe={(r['teamId'],r['sweaterNumber']):r['playerId'] for r in pb['rosterSpots']}
    toi={}
    for side,tid in (('TV',away['id']),('TH',home['id'])):
        for num,v in toi_report(f"{box['season']}",gid,side).items():
            p=swe.get((tid,num))
            if p is not None: toi[p]=v
    att=collections.Counter()
    for p in pb['plays']:
        if p.get('periodDescriptor',{}).get('periodType')=='SO': continue
        k=p['typeDescKey']; dd=p.get('details',{})
        if k=='goal' and 'shotType' not in dd: continue  # goals without shotType are not counted as attempts by the NHL stats feed
        if k in ('goal','shot-on-goal','missed-shot','blocked-shot'):
            sid=dd.get('shootingPlayerId') or dd.get('scoringPlayerId')
            if sid: att[sid]+=1
    out=[]
    for side,team,opp,hr in (('awayTeam',away,home,'R'),('homeTeam',home,away,'H')):
        for grp in ('forwards','defense'):
            for p in box['playerByGameStats'][side][grp]:
                if p['toi']=='00:00': continue  # dressed but did not play: omitted by the stats feed too
                pid=p['playerId']
                if pid not in toi: raise RuntimeError(f'no Time On Ice report row for game {gid} player {pid}')
                out.append(dict(playerId=pid,gameId=gid,shots=p['sog'],timeOnIcePerGame=float(mmss(p['toi'])),
                    positionCode=p['position'],teamAbbrev=team['abbrev'],opponentTeamAbbrev=opp['abbrev'],homeRoad=hr,
                    gameDate=box['gameDate'],skaterFullName=full_name(pid,roster),
                    ppTimeOnIce=int(toi[pid]['pp']),shTimeOnIce=int(toi[pid]['sh']),totalShotAttempts=int(att[pid]),season=season))
    if len(out)<30 or len({r['teamAbbrev'] for r in out})<2: raise RuntimeError(f'game {gid}: only {len(out)} skater rows')
    return out
def fetch_game_rows_retry(gid,season,attempts=3):
    """game_rows with up to 3 attempts; backoff 2s then 4s. Raises only if every attempt fails."""
    last=None
    for i in range(attempts):
        try:
            return game_rows(gid,season)
        except Exception as e:
            last=e
            if i==attempts-1:
                raise
            delay=2*(2**i)  # 2s, then 4s
            print(f'WARN retry game {gid} attempt {i+1}/{attempts} failed: {type(e).__name__}: {e}; sleeping {delay}s',flush=True)
            time.sleep(delay)
    raise last
def fetch_games(gids,season):
    rows=[]
    with cf.ThreadPoolExecutor(6) as ex:
        for r in ex.map(lambda g: fetch_game_rows_retry(g,season),gids): rows+=r
    return rows
out=[]
for s,(a,b) in SEAS.items():
    f=f'data/s{s}.pkl'
    if os.path.exists(f) and s!=2026: continue
    old=pd.read_pickle(f) if os.path.exists(f) else None
    if old is not None:  # keep the stats-feed spelling of names already seen (roster/landing names can differ, e.g. Will/William Borgen)
        NAMES.update(old.drop_duplicates('playerId',keep='last').set_index('playerId').skaterFullName.to_dict())
    games=schedule(a,b)
    have=set(old.gameId.unique()) if old is not None else set()
    refresh_days=int(os.environ.get('FETCH_REFRESH_DAYS','5')) if s==2026 else 0
    refresh_cutoff=(dt.date.today()-dt.timedelta(days=refresh_days)).isoformat() if refresh_days>0 else '9999-99-99'
    refresh_gids={g for gd,g in games if gd>=refresh_cutoff}
    todo=[g for _,g in games if (g not in have) or (g in refresh_gids)]
    if old is not None and not todo:
        print(s,len(old),'no new completed games',flush=True); continue
    new=pd.DataFrame(fetch_games(todo,s),columns=COLS)
    if old is not None:
        for c in COLS: new[c]=new[c].astype(old[c].dtype)
        df=pd.concat([old[~old.gameId.isin(todo)],new],ignore_index=True)
    else:
        df=new
        for c,t in {'playerId':'int64','gameId':'int64','shots':'int64','timeOnIcePerGame':'float64','ppTimeOnIce':'int64','shTimeOnIce':'int64','totalShotAttempts':'int64','season':'int64'}.items(): df[c]=df[c].astype(t)
    # Invalidate shadow/edge8_band/box_cache JSONs for refreshed games so stat corrections propagate
    box_cache_dir=os.path.join('shadow','edge8_band','box_cache')
    if os.path.isdir(box_cache_dir):
        for gid in todo:
            cfp=os.path.join(box_cache_dir,f'{int(gid)}.json')
            if os.path.exists(cfp):
                try: os.remove(cfp)
                except OSError: pass
    df=df.sort_values(['gameId','playerId'],kind='stable').reset_index(drop=True)[COLS]
    if s==2021 and df.totalShotAttempts.isna().all() and os.path.exists('audit/attempts_2021.pkl'):  # NHL realtime report has no 2021-22 attempts; filled from play-by-play (audit/attempts_pbp.py, 2026-10-17)
        df=df.drop(columns='totalShotAttempts').merge(pd.read_pickle('audit/attempts_2021.pkl').rename(columns={'att_pbp':'totalShotAttempts'}),on=['gameId','playerId'],how='left'); df['totalShotAttempts']=df.totalShotAttempts.fillna(0).astype(int)
    df['season']=s
    from apply_overrides import apply; df=apply(df)  # official-boxscore corrections (data/stat_overrides.csv)
    if s==2026 and os.path.exists(f) and len(df)<0.95*len(pd.read_pickle(f)): raise SystemExit(f'refusing to overwrite {f}: {len(df)} rows < 95% of existing (truncated fetch?)')
    df.to_pickle(f); print(s,len(df),f'added {len(todo)} games',flush=True)
