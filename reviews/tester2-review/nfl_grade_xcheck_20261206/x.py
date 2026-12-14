import json,subprocess,pandas as pd,re,unicodedata
def norm(n):
    n=unicodedata.normalize('NFKD',n).encode('ascii','ignore').decode().lower()
    n=re.sub(r'[^a-z ]','',n.replace('-',' ')); n=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',n); return ''.join(n.split())
sb=json.loads(subprocess.check_output(['curl','-s','https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=20261206']))
stats={}  # (gamekey norm, player) -> dict
games={}
for e in sb['events']:
    s=json.loads(subprocess.check_output(['curl','-s',f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={e['id']}"]))
    teams=[c['team']['displayName'] for c in e['competitions'][0]['competitors']]
    for t in s['boxscore'].get('players',[]):
        for st in t['statistics']:
            k={'passing':('pass_yds',1),'rushing':('rush_yds',1),'receiving':('rec_yds',1)}.get(st['name'])
            if not k: continue
            for a in st['athletes']:
                stats.setdefault((e['id'],norm(a['athlete']['displayName'])),{})[k[0]]=float(a['stats'][1])
                stats[(e['id'],norm(a['athlete']['displayName']))]['_played']=1
    games[e['id']]=teams
def find(game,player):
    hits=[(k,v) for k,v in stats.items() if k[1]==norm(player) and all(any(w in game for w in [tm]) for tm in games[k[0]])]
    if not hits: hits=[(k,v) for k,v in stats.items() if k[1]==norm(player)]
    return hits[0][1] if hits else None
def pay(p): return 100/abs(p) if p<0 else p/100
def chk(df,mkt,side,res,price,win,loss,void,label):
    bad=0
    for i,r in df.iterrows():
        v=find(r.game,r.player); mk=r[mkt]
        if v is None: exp=void; act=None
        else:
            act=v.get({'reception_yds':'rec_yds','rushing_yds':'rush_yds','passing_yds':'pass_yds'}.get(mk,mk),0.0)
            over=str(r[side]).lower().startswith('o')
            exp=void if act==r.line else (win if (act>r.line)==over else loss)
        u = 0 if exp==void else (round(pay(r[price]),3) if exp==win else -1)
        if exp!=r[res] or (r.actual==r.actual and act is not None and abs(act-r.actual)>0.01) or abs(u-r.units)>0.01:
            bad+=1; print(label,r.player,r[mkt],r[side],r.line,'ledger',r.actual,r[res],r.units,'| mine',act,exp,u)
    print(label,'rows',len(df),'mismatches',bad)
S=pd.read_csv('/mnt/bot/workspace/props-finder/analysis/shadow_modelled_ledger.csv'); S=S[S.slate_date=='2026-12-06']
chk(S,'market','side','result','price','win','loss','void','SHADOW')
w=S[S.result!='void']; print('shadow', (w.result=='win').sum(),'-',(w.result=='loss').sum(), round(S.units.sum(),2))
M=pd.read_csv('/mnt/bot/workspace/nfl-props/sidecars/evidence/majority/graded_sides.csv'); M=M[M.grade_date_pt=='2026-12-06']
chk(M,'market','side','result','dk_price','W','L','V','MAJ')
for lab,m in [('5+',M.agrees_n>=5),('=5',M.agrees_n==5),('4',M.agrees_n==4)]:
    x=M[m]; print(lab,(x.result=='W').sum(),'-',(x.result=='L').sum(),round(x.units.sum(),2))
