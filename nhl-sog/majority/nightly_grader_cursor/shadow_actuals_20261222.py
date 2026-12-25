import csv
import pandas as pd

df=pd.read_pickle('/workspace/nhl-sog/models_extra/data/forward/goalie_2026.pkl')
df['gameDate']=pd.to_datetime(df['gameDate']).dt.strftime('%Y-%m-%d')
df['playerId']=df['playerId'].astype(str)

sb=list(csv.DictReader(open('/workspace/nhl-sog/majority/nightly_grader_cursor/shadow_forward.before_20261222.csv')))
sa=list(csv.DictReader(open('/workspace/nhl-sog/models_extra/shadow/forward_picks.csv')))
def sk(r):
    return (r['model'], r['period'], r['game_date'], r['espn_id'], r['playerId'], r['pick'], r['line'])
sbm={sk(r) for r in sb}
news=[]
for r in sa:
    if r['model'] not in ('saves','saves_bc') or r['period']!='forward':
        continue
    if sk(r) not in sbm and (r.get('pick_result') or '').strip() not in ('','PENDING','pending'):
        news.append(r)

print('shadow playerId sample', news[0]['playerId'], news[0]['espn_id'])
for r in sorted(news, key=lambda r: (r['game_date'], r['game'], r['player'], r['model'])):
    pid=str(r['playerId']).split('.')[0]
    hit=df[(df['playerId']==pid) & (df['gameDate']==r['game_date'])]
    if len(hit)==0:
        hit=df[(df['goalieFullName']==r['player']) & (df['gameDate']==r['game_date'])]
    if len(hit)==1:
        h=hit.iloc[0]
        print(f"{r['game_date']}|{r['player']}|{h['teamAbbrev']}|{r['game']}|{r['pick']}|{r['line']}|{r['pick_price']}|{r['model']}|{r['pick_result']}|saves={h['saves']}|started={h['gamesStarted']}")
    else:
        print(f"{r['game_date']}|{r['player']}|?|{r['game']}|{r['pick']}|{r['line']}|{r['pick_price']}|{r['model']}|{r['pick_result']}|matches={len(hit)}|pid={pid}")
