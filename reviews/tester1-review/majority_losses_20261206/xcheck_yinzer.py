import pandas as pd, numpy as np
W='tester1-review/majority_losses_20261206'
g=pd.read_pickle(f'{W}/s2026.pkl'); g['gameDate']=pd.to_datetime(g.gameDate)
d=pd.read_csv(f'{W}/graded_sides.csv'); d=d[d.result.isin(['W','L'])].copy()
d['W']=(d.result=='W').astype(int); d['gdt']=pd.to_datetime(d.date.astype(str))
pos=g.drop_duplicates('playerId',keep='last').set_index('playerId').positionCode
d['pos']=d.nhl_id.map(pos).map(lambda p:'D' if p=='D' else 'F')
g=g.sort_values('gameDate')
def avg10(r):
    h=g[(g.playerId==r.nhl_id)&(g.gameDate<r.gdt)].tail(10); return h.shots.mean() if len(h) else np.nan
d['avg10']=d.apply(avg10,axis=1); d['cush']=d.avg10-d.line
d['half']=np.where(d.date<20261120,'H1','H2')
def s(df,lab):
    out=[]
    for h in ['all','H1','H2']:
        x=df if h=='all' else df[df.half==h]; out.append(f"{h} {x.W.sum()}-{len(x)-x.W.sum()} {x.units.sum():+.2f}u")
    print(f"{lab:34s} "+' | '.join(out))
f5=d[d.agrees_n>=5]; f4=d[d.agrees_n==4]
s(f5,'5+ all')
s(f5[(f5.side=='OVER')&(f5.line==2.5)],'5+ O2.5')
s(f5[(f5.side=='OVER')&(f5.line==2.5)&(f5.pos=='F')],'5+ O2.5 F')
s(f5[(f5.side=='OVER')&(f5.line==2.5)&(f5.pos=='D')],'5+ O2.5 D')
n=f5.groupby(['date','gameId']).player.transform('size')
s(f5[n>=4],'5+ game with 4+ sides'); s(f5[n.between(2,3)],'5+ game with 2-3'); s(f5[n==1],'5+ game with 1')
o4=f4[f4.side=='OVER']
s(o4,'4/7 OVER'); s(o4[o4.cush.between(0,0.5)],'4/7 OVER cush 0-0.5'); s(o4[o4.cush>0.5],'4/7 OVER cush>0.5'); s(o4[o4.cush<0],'4/7 OVER cush<0')
oa=d[(d.agrees_n>=4)&(d.side=='OVER')]; s(oa[oa.cush.between(0,0.5)],'4+ OVER cush 0-0.5')
s(f4[f4.side=='UNDER'],'4/7 UNDER')
wk=d.date>=20261129; s(f4[wk&(f4.side=='OVER')],'4/7 OVER last wk'); s(d[wk&(d.agrees_n==4)],'4/7 last wk')
