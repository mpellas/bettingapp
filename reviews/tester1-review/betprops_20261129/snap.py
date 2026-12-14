"""BetProps NHL board snapshot (Tester1, paper/read-only). Usage: python3 snap.py YYYYMMDD(PT slate)
Fetches the public board page, then the page's own per-game JSON (same calls the browser makes, no login),
for games whose start is on that PT date. Saves raw JSON to raw/<date>_<HHMM>/ and a flat shots table."""
import json,re,sys,os,urllib.request,urllib.parse,datetime as dt
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); H={'User-Agent':'Mozilla/5.0','Referer':'https://bet-props.com/Nhl/odds'}
D=sys.argv[1]; now=dt.datetime.now(PT); out=f'raw/{D}_{now:%H%M}'; os.makedirs(out,exist_ok=True)
get=lambda u: urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30).read()
t=get('https://bet-props.com/Nhl/odds').decode('utf-8','ignore')
fx=json.loads(re.search(r'id="odds-fixtures-data"[^>]*>(.*?)</script>',t,re.S).group(1))
rows=[]
for m in fx:
    st=dt.datetime.fromisoformat(m['start_utc'].replace('Z','+00:00')).astimezone(PT)
    if st.strftime('%Y%m%d')!=D: continue
    q=urllib.parse.urlencode({'match_id':m['id'],'token':m['api_token'],'details':'1'})
    j=json.loads(get('https://bet-props.com/api/nhl_odds/?'+q)); open(f"{out}/{m['id']}.json",'w').write(json.dumps(j))
    g=j['match_data'][0]
    for p in g.get('players') or []:
        for L in (p['props'].get('skott') or {}).get('all_lines',[]):
            for b,o in L['by_bookie'].items():
                if o.get('over') or o.get('under'):
                    rows.append({'fetched_pt':f'{now:%Y-%m-%d %H:%M}','game':m['teams'],'start_pt':f'{st:%H:%M}','player':p['name'],
                                 'team':p.get('team_acronym'),'line':L['line'],'book':b,'over_dec':o.get('over'),'under_dec':o.get('under')})
    print(m['teams'], st.strftime('%H:%M'), 'players', len(g.get('players') or []), 'locked', sum((g.get('locked_players') or {}).values()) if isinstance(g.get('locked_players'),dict) else g.get('locked_players'))
import csv
with open(f'{out}/shots.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]) if rows else ['none']); w.writeheader(); w.writerows(rows)
print(len(rows),'shots book-lines ->',out)
