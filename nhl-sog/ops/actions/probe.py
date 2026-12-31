"""Reachability probe for the data sources the pipeline needs (prints one line per source). Run from nhl-sog/."""
import requests, time
H = {'User-Agent': 'Mozilla/5.0'}
URLS = {
    'nhl api-web schedule': 'https://api-web.nhle.com/v1/schedule/now',
    'nhl api-web boxscore': 'https://api-web.nhle.com/v1/gamecenter/2026020641/boxscore',
    'nhl.com TOI report': 'https://www.nhl.com/scores/htmlreports/20262027/TH020641.HTM',
    'nhl player search': 'https://search.d3.nhle.com/api/v1/search/player?culture=en-us&limit=1&q=barkov&active=true',
    'espn scoreboard': 'https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard',
    'dailyfaceoff lines': 'https://www.dailyfaceoff.com/teams/florida-panthers/line-combinations',
    'moneypuck': 'https://moneypuck.com/moneypuck/playerData/seasonSummary/2026/regular/skaters.csv',
    'novig catalog': 'https://api.novig.com/v3/public/catalog/events?league=NHL',
}
out = []
for name, u in URLS.items():
    t = time.time()
    try:
        r = requests.get(u, headers=H, timeout=20)
        body = r.text[:60].replace('\n', ' ')
        out.append(f'{name}: HTTP {r.status_code}, {len(r.content)} bytes, {time.time()-t:.1f}s, starts "{body}"')
    except Exception as e:
        out.append(f'{name}: FAILED {type(e).__name__}: {str(e)[:80]}')
print('\n'.join(out))
