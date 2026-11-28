import json,glob,os,subprocess,pandas as pd
R='/workspace/nhl-sog'
led=pd.read_csv(f'{R}/models_extra/shadow/forward_picks.csv',dtype={'event':str,'espn_id':str})
MK={'points':('Total Points','Points Milestones'),'saves':('Total Saves','Goalkeeper Saves Milestones')}
def mk(m): return 'saves' if m.startswith('saves') else 'points'
# raw D: latest D snapshot by captured_utc per event
D={}
for f in glob.glob(f'{R}/captures/2026112[34]/extra/*_D_*.json'):
    try: s=json.load(open(f))
    except Exception as e: print('bad',f,e); continue
    if s.get('tag')!='D' or not (150<=s['minutes_to_start']<=210): continue
    e=s['event']
    if e not in D or s['captured_utc']>D[e]['captured_utc']: D[e]=s
def dprice(ev,aid,market,line,side):
    s=D.get(ev); 
    if not s: return None,None,None
    tot,ms=MK[market]
    T=[p for p in s['items'] if p['espn_id']==aid and p['type']==tot and p.get('line') is not None and float(p['line'])==line]
    if len(T)!=2: return None,None,None
    M={p['target']:p['american'] for p in s['items'] if p['espn_id']==aid and p['type']==ms}
    m=M.get(line+0.5)
    if m is not None and (T[0]['american']==m)!=(T[1]['american']==m):
        ov,un=(T[0],T[1]) if T[0]['american']==m else (T[1],T[0]); how='milestone'
    else: ov,un=T; how='order'
    p=ov if side=='over' else un
    return float(p['american']),p.get('nhl_id'),how
# NHL.com boxscores
def nhl_games(day):
    j=json.loads(subprocess.run(['curl','-s','-A','Mozilla/5.0',f'https://api-web.nhle.com/v1/score/{day}'],capture_output=True,text=True).stdout)
    return {(g['awayTeam']['abbrev'],g['homeTeam']['abbrev']):g['id'] for g in j['games']}
G=nhl_games('2026-11-23')
BX={}
def box(gid):
    if gid not in BX:
        j=json.loads(subprocess.run(['curl','-s','-A','Mozilla/5.0',f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore'],capture_output=True,text=True).stdout)
        st={}
        for side in ('awayTeam','homeTeam'):
            t=j['playerByGameStats'][side]
            for grp in ('forwards','defense'):
                for p in t[grp]: st[p['playerId']]={'points':p['points'],'toi':p['toi']}
            for p in t['goalies']: st[p['playerId']]={'saves':p.get('saves'),'toi':p['toi']}
        BX[gid]=(j['gameState'],st)
    return BX[gid]
out=[]
for _,r in led.iterrows():
    s=D.get(r.event); m=mk(r.model)
    price,nid,how=dprice(r.event,r.espn_id,m,float(r.line),r.pick)
    gid=G.get((s['away_abbr'] if s else None, s['home_abbr'] if s else None))
    if gid is None and s:  # abbr mismatch fallback
        gid=[v for k,v in G.items() if s['home_abbr'][:2]==k[1][:2]]; gid=gid[0] if gid else None
    state,st=box(gid) if gid else (None,{})
    nid=nid or r.playerId
    y=st.get(int(nid),{}).get(m)
    if y is None or (m=='saves' and st.get(int(nid),{}).get('toi') in ('00:00',None)): res='VOID'
    else:
        o='win' if y>r.line else 'loss' if y<r.line else 'push'
        res=o if r.pick=='over' else {'win':'loss','loss':'win','push':'push'}[o]
    u=None if price is None or res not in('win','loss','push') else (0 if res=='push' else -1 if res=='loss' else (price/100 if price>0 else 100/-price))
    out.append(dict(model=r.model,player=r.player,event=r.event,gid=gid,line=r.line,pick=r.pick,led_price=r.pick_price,raw_D=price,how=how,nhl_id=nid,led_pid=r.playerId,actual=y,led_res=r.pick_result,my_res=res,units=u,gstate=state))
o=pd.DataFrame(out); o.to_csv('rebuild.csv',index=False)
o['inb']=o.raw_D>=-150
print('price mismatch:',(o.led_price!=o.raw_D).sum(),' result mismatch:',(o.led_res!=o.my_res).sum(),' pid mismatch:',(o.nhl_id.astype(float)!=o.led_pid).sum())
print(o[(o.led_price!=o.raw_D)|(o.led_res!=o.my_res)].to_string())
for m,g in o.groupby('model'):
    for lab,h in (('all',g),('band',g[g.inb])):
        print(m,lab,(h.my_res=='win').sum(),'-',(h.my_res=='loss').sum(),'push',(h.my_res=='push').sum(),round(h.units.sum(),2),'n',len(h))
print('games',G)
