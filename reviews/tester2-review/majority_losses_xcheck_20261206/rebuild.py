import pandas as pd, glob, os, json, urllib.request, time
L=pd.read_csv('/mnt/bot/workspace/nhl-sog/majority/graded_sides.csv'); L=L[L.agrees_n>=5].copy()
# sheet fields: model_mu, recent_mu from same-day sheets (latest pass at or before list time)
rows=[]
for f in glob.glob('/mnt/bot/workspace/nhl-sog/sheets/2026*_picks*.xlsx'):
    try: s=pd.read_excel(f,'Picks',usecols=['player','side','line','model_mu','recent_mu'])
    except Exception: continue
    s['date']=int(os.path.basename(f)[:8]); s['f']=os.path.basename(f); rows.append(s)
S=pd.concat(rows); S['side']=S.side.str.upper()
S=S.drop_duplicates(['date','player','side','line'],keep='last')
L=L.merge(S,on=['date','player','side','line'],how='left')
# raw NHL game logs for hot streak
os.makedirs('gl',exist_ok=True)
def gl(pid):
    f=f'gl/{pid}.json'
    if not os.path.exists(f):
        r=urllib.request.Request(f'https://api-web.nhle.com/v1/player/{pid}/game-log/20262027/2',headers={'User-Agent':'Mozilla/5.0'})
        open(f,'w').write(urllib.request.urlopen(r).read().decode()); time.sleep(0.1)
    return pd.DataFrame(json.load(open(f))['gameLog'])
hot=[]
for _,r in L.iterrows():
    g=gl(int(r.nhl_id)); g['d']=g.gameDate.str.replace('-','').astype(int)
    p=g[g.d<r.date].sort_values('d').tail(5)
    hit=(p.shots>r.line) if r.side=='OVER' else (p.shots<r.line)
    hot.append(int(hit.sum()) if len(p)==5 else None)
L['hits5']=hot
L['f_hot']=L.hits5>=4
gap=(L.model_mu-L.recent_mu)*L.side.map({'OVER':1,'UNDER':-1})
L['f_gap']=gap>0.3
L['f_o25']=(L.side=='OVER')&(L.line==2.5)
L['flag']=L.f_hot|L.f_gap|L.f_o25
L['half']=(L.date>=20261120).map({False:'H1',True:'H2'})
L.to_csv('rebuilt.csv',index=False)
def rec(x): return f"{(x.result=='W').sum()}-{(x.result=='L').sum()}, {x.units.sum():+.2f}u (n={len(x)})"
print('all',rec(L),'missing sheet',L.model_mu.isna().sum(),'missing hits5',L.hits5.isna().sum())
for c in ['f_hot','f_gap','f_o25','flag']:
    for v in (True,False):
        x=L[L[c]==v]; print(c,v,rec(x),'| in band',rec(x[x.in_band==True]),'| H1',rec(x[x.half=='H1']),'| H2',rec(x[x.half=='H2']))
w=L[L.date>=20261129]; print('week',rec(w),'flagged',rec(w[w.flag]),'clean',rec(w[~w.flag]),'losses flagged',(w[w.result=='L'].flag).sum(),'of',(w.result=='L').sum())
