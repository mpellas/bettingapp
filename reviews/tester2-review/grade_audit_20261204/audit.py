import pandas as pd, json, urllib.request, os, time
d=pd.read_csv('/mnt/bot/workspace/nhl-sog/majority/graded_sides.csv')
def box(g):
    f=f'box/{g}.json'
    if not os.path.exists(f) or os.path.getsize(f)==0:
        open(f,'w').write(urllib.request.urlopen(urllib.request.Request(f'https://api-web.nhle.com/v1/gamecenter/{g}/boxscore',headers={'User-Agent':'Mozilla/5.0'})).read().decode()); time.sleep(0.15)
    return json.load(open(f))
S={}
for g in d.gameId.unique():
    b=box(int(g))
    for tm in ('awayTeam','homeTeam'):
        for grp in ('forwards','defense'):
            for p in b['playerByGameStats'][tm][grp]: S[(int(g),p['playerId'])]=p.get('sog')
out=[]
for _,r in d.iterrows():
    a=S.get((int(r.gameId),int(r.nhl_id)))
    if a is None: exp='void'
    else: exp='W' if ((a>r.line) if r.side.upper()=='OVER' else (a<r.line)) else 'L'
    if exp!=r.result or (a is not None and a!=r.actual): out.append(dict(date=r.date,player=r.player,side=r.side,line=r.line,price=r.price,ledger_actual=r.actual,nhl_sog=a,ledger=r.result,expected=exp))
print(pd.DataFrame(out).to_string() if out else 'ALL MATCH', len(d))
