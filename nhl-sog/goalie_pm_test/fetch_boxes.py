"""Read-only pull of free NHL gamecenter boxscores (api-web.nhle.com) into goalie_pm_test/box/ only.
Reuses local copies in data/catchup_box/ when present."""
import requests, pandas as pd, os, json, shutil, time, concurrent.futures as cf
S = pd.read_csv('schedule.csv')
os.makedirs('box', exist_ok=True)
def get(gid):
    p = f'box/{gid}.json'
    if os.path.exists(p): return gid, 'have'
    loc = f'/workspace/nhl-sog/data/catchup_box/{gid}.json'
    if os.path.exists(loc):
        shutil.copy(loc, p); return gid, 'local'
    for t in range(5):
        try:
            r = requests.get(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore', timeout=(10, 30))
            if r.status_code == 429: time.sleep(5 * (t + 1)); continue
            r.raise_for_status(); j = r.json(); break
        except Exception: time.sleep(2 * (t + 1))
    else: return gid, 'fail'
    json.dump(j, open(p, 'w')); return gid, 'fetched'
c = {}
with cf.ThreadPoolExecutor(6) as ex:
    for gid, st in ex.map(get, S.gameId):
        c[st] = c.get(st, 0) + 1
print(c, 'files', len(os.listdir('box')))
