"""Run a pipeline script with polite NHL API access (GitHub runners share IPs, and api-web.nhle.com answers 429 to bursts).

Usage (from nhl-sog/):  python3 ops/actions/throttle.py SCRIPT.py [args...]
Without editing the script: thread pools are capped at 2 workers, and every requests call to an NHL host that gets
HTTP 429 (or 5xx) waits (Retry-After, else 2, 4, 8 ... up to 60 s) and retries, up to 8 times. Other hosts are untouched.
"""
import concurrent.futures as cf
import random, runpy, sys, time
import selectors, select, socket, ssl  # noqa: F401  (import in the main thread before worker threads start)
import requests

NHL_HOSTS = ('nhle.com', 'nhl.com')
_orig = requests.sessions.Session.request


def _request(self, method, url, **kw):
    r = None
    for i in range(8):
        r = _orig(self, method, url, **kw)
        if not any(h in str(url) for h in NHL_HOSTS) or (r.status_code != 429 and r.status_code < 500):
            return r
        ra = r.headers.get('Retry-After', '')
        wait = float(ra) if ra.isdigit() else min(60.0, 2.0 ** (i + 1)) + random.random()
        print(f'throttle: HTTP {r.status_code} from {str(url)[:80]}; waiting {wait:.0f}s (try {i + 1}/8)', file=sys.stderr)
        time.sleep(wait)
    return r


requests.sessions.Session.request = _request


class _Pool(cf.ThreadPoolExecutor):
    def __init__(self, max_workers=None, *a, **k):
        super().__init__(min(max_workers or 2, 2), *a, **k)


cf.ThreadPoolExecutor = _Pool

if __name__ == '__main__':
    script = sys.argv[1]
    sys.argv = sys.argv[1:]
    sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(script)))
    runpy.run_path(script, run_name='__main__')
