import requests,pandas as pd
H={'User-Agent':'Mozilla/5.0'}; R='/workspace/nhl-sog/models_extra/'
cache={}
def games(d):
    if d not in cache:
        s=requests.get(f'https://api-web.nhle.com/v1/score/{d}',headers=H).json()['games']; out=[]
        for g in s:
            b=requests.get(f"https://api-web.nhle.com/v1/gamecenter/{g['id']}/boxscore",headers=H).json()
            gl={p['playerId']:p for sd in ['awayTeam','homeTeam'] for p in b['playerByGameStats'][sd]['goalies']}
            out.append(dict(a=g['awayTeam']['abbrev'],h=g['homeTeam']['abbrev'],as_=g['awayTeam']['score'],hs=g['homeTeam']['score'],gl=gl,state=g['gameState']))
        cache[d]=out
    return cache[d]
def u(p,w): return (100/abs(p) if p<0 else p/100) if w else -1.0
def etdate(s): return (pd.Timestamp(s.replace('Z','+00:00'))-pd.Timedelta(hours=5)).strftime('%Y-%m-%d')
s=pd.read_csv(R+'saves_pregame/forward_picks.csv')
rows=[]
for _,r in s.iterrows():
    sv=None
    for g in games(etdate(r.start_utc)):
        if r.playerId in g['gl']: p=g['gl'][r.playerId]; sv=p.get('saves'); toi=p.get('toi'); st=p.get('starter')
    w=(sv>r.line) if r.pick=='over' else (sv<r.line)
    rows.append(dict(date=r.game_date_et,player=r.player,model=r.model,line=r.line,pick=r.pick,price=r.pick_price,in_band=r.in_band,their=r.result,their_sv=r.actual_saves,their_u=r.units,my_sv=sv,toi=toi,starter=st,my=('win' if w else 'loss'),my_u=u(r.pick_price,w)))
d=pd.DataFrame(rows); d['ok']=(d.their==d.my)&(d.their_sv==d.my_sv)&((d.their_u-d.my_u).abs()<1e-6)
d.to_csv('saves_regrade.csv',index=False)
print('saves rows',len(d),'mismatches',(~d.ok).sum()); print(d[~d.ok])
for m in ['saves','saves_bc']:
    x=d[d.model==m]; t=x[x.date=='2026-12-08']; b=x[x.in_band]
    print(m,'night',(t.my=='win').sum(),'-',(t.my=='loss').sum(),round(t.my_u.sum(),2),'| inband cum',(b.my=='win').sum(),'-',(b.my=='loss').sum(),round(b.my_u.sum(),2))
p=pd.read_csv(R+'puckline/forward_picks.csv'); pr=[]
for _,r in p.iterrows():
    a,h=r.game.split(' at ')
    for g in games(etdate(r.start_utc)):
        pass
    d8=etdate(r.start_utc); gm=[g for g in games(d8)]
    # match by team abbrev
    g=[g for g in gm if r.team in (g['a'],g['h'])][0]
    mine,opp=(g['as_'],g['hs']) if r.team==g['a'] else (g['hs'],g['as_'])
    w=(mine+r.line-opp)>0
    pr.append(dict(game=r.game,team=r.team,line=r.line,price=r.price,score=f"{g['a']} {g['as_']}-{g['hs']} {g['h']}",their=r.result,my='win' if w else 'loss',their_u=r.units,my_u=u(r.price,w)))
q=pd.DataFrame(pr); q['ok']=(q.their==q.my)&((q.their_u-q.my_u).abs()<1e-6); q.to_csv('puckline_regrade.csv',index=False); print(q.to_string())
