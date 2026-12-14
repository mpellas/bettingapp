"""Pull nflverse data via nflreadpy (read-only downloads from github.com/nflverse/nflverse-data releases). Saves parquet snapshots + pull time."""
import nflreadpy as nfl, datetime, json
out={}
for name,fn in [('schedules',lambda: nfl.load_schedules([2025,2026])),('injuries_2026',lambda: nfl.load_injuries(2026)),('injuries_2025',lambda: nfl.load_injuries(2025)),
                ('rosters_weekly_2026',lambda: nfl.load_rosters_weekly(2026)),('depth_charts_2026',lambda: nfl.load_depth_charts(2026))]:
    try:
        df=fn(); df.write_parquet(f'data/{name}.parquet'); out[name]={'rows':df.height,'cols':df.columns}
    except Exception as e: out[name]={'error':repr(e)}
out['pulled_at_pt']=datetime.datetime.now().astimezone().isoformat()
json.dump(out,open('data/pull_log.json','w'),indent=1); print(json.dumps({k:(v if k=='pulled_at_pt' else {kk:(vv if kk!='cols' else len(vv)) for kk,vv in v.items()}) for k,v in out.items()},indent=1))
