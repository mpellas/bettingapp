import json,pandas as pd
from zoneinfo import ZoneInfo
SN='/workspace/nfl-props/data/snapshots'
L=[json.loads(l) for l in open(SN+'/capture_log.jsonl') if l.strip()]
R=pd.read_csv('spread_model/backtest/research_2026_wk4_11.csv'); R=R[R.reason=='pick']
sp=pd.read_csv('in/nfl_spread.csv')
bad=0;later=0;n=0
for g in R.itertuples():
    ev=str(g.event); rows=sp[(sp.event.astype(str)==ev)]
    dcap=rows.D_captured_utc.iloc[0]
    caps=[r for r in L if str(r.get('event_id'))==ev]
    kick=pd.Timestamp(g.kickoff_utc)
    # any odds-bearing capture between D and kick-3h that should have been D instead?
    for r in caps:
        t=pd.Timestamp(r['captured_at_utc'])
        if pd.Timestamp(dcap)<t<=kick-pd.Timedelta(hours=3) and any('_odds_' in f['file'] for f in r.get('files') or []): later+=1
    rec=[r for r in caps if r['captured_at_utc']==dcap][0]
    day=pd.Timestamp(dcap).tz_convert(ZoneInfo('America/Los_Angeles')).strftime('%Y-%m-%d')
    f=[f for f in rec['files'] if '_odds_' in f['file']][0]
    it=json.load(open(f"{SN}/{day}/{f['file']}"))['items'][0]
    s=it['homeTeamOdds' if g.pick_side=='home' else 'awayTeamOdds']['current']
    line=float(str(s['pointSpread']['american']).replace('−','-')); pr=float(str(s['spread']['american']).replace('−','-'))
    n+=1
    if line!=g.pick_line or pr!=g.pick_price: bad+=1; print(ev,line,pr,g.pick_line,g.pick_price)
print('checked',n,'mismatch',bad,'later odds captures before kick-3h',later)
