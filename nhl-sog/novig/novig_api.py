"""Minimal signed client for Novig's v3 API (docs.novig.com). Needs only the standard library and `cryptography`.

Keys live in nhl-sog/data/secrets/ (git-ignored), one pair of files per key:
  novig_<env>_<role>.pem      the private key (the .pem the Novig site downloaded, renamed)
  novig_<env>_<role>_key_id   the key ID shown next to it on Profile > Settings > Novig API (one line)
env is paper or prod; role is mgmt (management key, made on the website) or trading (made by `trader.py setup`).

Signing (docs.novig.com/api/signing): six lines joined by LF, no trailing newline:
  NOVIG-V3, timestamp ms, METHOD, path, canonical query, sha256 hex of the body bytes.
Headers: Novig-Key-Id, Novig-Timestamp, Novig-Signature (base64; Ed25519 raw 64 bytes, P-256 DER)."""
import base64, hashlib, json, os, time, urllib.error, urllib.parse, urllib.request
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SECRETS = os.path.join(ROOT, 'data', 'secrets')
HOSTS = {'paper': 'https://api.paper.novig.com', 'prod': 'https://api.novig.com'}
EMPTY_SHA = hashlib.sha256(b'').hexdigest()


class NovigError(Exception):
    def __init__(self, status, text, path):
        super().__init__(f'{status} on {path}: {text[:300]}'); self.status, self.text, self.path = status, text, path


def key_paths(env, role):
    base = os.path.join(SECRETS, f'novig_{env}_{role}')
    return base + '.pem', base + '_key_id'


def have_key(env, role):
    pem, kid = key_paths(env, role); return os.path.exists(pem) and os.path.exists(kid)


def load_key(env, role):
    pem, kid = key_paths(env, role)
    if not (os.path.exists(pem) and os.path.exists(kid)):
        raise FileNotFoundError(f'missing {os.path.basename(pem)} or {os.path.basename(kid)} in data/secrets/')
    key = serialization.load_pem_private_key(open(pem, 'rb').read(), None)
    return open(kid).read().strip(), key


def canonical_query(q):
    """Docs rule: split on &, split each pair at the first =, URI-decode (a bare + stays +), re-encode keeping only
    ALPHA DIGIT - . _ ~ (uppercase %XX for the rest), sort by name then value, join with &."""
    if not q: return ''
    if not isinstance(q, str): q = '&'.join(f'{k}={v}' for k, v in (q.items() if isinstance(q, dict) else q))
    pairs = []
    for part in q.split('&'):
        if not part: continue
        k, _, v = part.partition('=')
        enc = lambda s: urllib.parse.quote(urllib.parse.unquote(s), safe='-._~')
        pairs.append((enc(k), enc(v)))
    return '&'.join(f'{k}={v}' for k, v in sorted(pairs))


def sign(key, text):
    data = text.encode()
    if isinstance(key, ed25519.Ed25519PrivateKey): sig = key.sign(data)
    elif isinstance(key, ec.EllipticCurvePrivateKey): sig = key.sign(data, ec.ECDSA(hashes.SHA256()))
    else: raise TypeError('unsupported key type (need Ed25519 or P-256)')
    return base64.b64encode(sig).decode()


class Client:
    def __init__(self, env='paper', role='mgmt', timeout=20):
        if env not in HOSTS: raise ValueError('env must be paper or prod')
        self.env, self.role, self.host, self.timeout = env, role, HOSTS[env], timeout
        self.key_id, self.key = load_key(env, role); self.skew_ms = 0

    def sync_clock(self):
        """Measure local clock offset against GET /v3/time (free); requests must be within +-30 s."""
        try:
            t0 = time.time(); r = self.call('GET', '/v3/time'); t1 = time.time()
            ts = int(r.get('ts')) if isinstance(r, dict) else None
            if ts: self.skew_ms = ts - int((t0 + t1) / 2 * 1000)
        except Exception:
            pass
        return self.skew_ms

    def call(self, method, path, query=None, body=None):
        method = method.upper(); cq = canonical_query(query)
        raw = b'' if body is None else json.dumps(body, separators=(',', ':')).encode()
        ts = str(int(time.time() * 1000) + self.skew_ms)
        text = '\n'.join(['NOVIG-V3', ts, method, path, cq, hashlib.sha256(raw).hexdigest()])
        headers = {'Novig-Key-Id': self.key_id, 'Novig-Timestamp': ts, 'Novig-Signature': sign(self.key, text), 'Accept': 'application/json'}
        if body is not None: headers['Content-Type'] = 'application/json'
        url = self.host + path + (('?' + cq) if cq else '')
        req = urllib.request.Request(url, data=raw if body is not None else None, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                out = r.read().decode() or 'null'
                return json.loads(out)
        except urllib.error.HTTPError as e:
            raise NovigError(e.code, e.read().decode(errors='replace'), path) from None


def new_trading_keypair():
    """Fresh Ed25519 keypair: (private PEM bytes, public SPKI PEM text). The public half goes to Novig."""
    k = ed25519.Ed25519PrivateKey.generate()
    priv = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    pub = k.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return priv, pub
