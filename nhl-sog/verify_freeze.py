"""NHL pick-code hash lock (Tester2, Nov 29, 2026; audit item 2, modeled on the NFL sidecars' verify_freeze).

    python verify_freeze.py              verify; exit 0 if every pinned file matches FREEZE_LOCK.json, else exit 1
    python verify_freeze.py lock "why"   (re)write FREEZE_LOCK.json; only after an approved change, reason required

Pins the files that decide NHL picks: the frozen champion and challenger, the pick and gate code, the evidence
tests, and the models_extra forward scorer and its models. It also checks that each model file's own sha256[:10]
equals the hash named in models/CURRENT and challenger/CHALLENGER. Run it first in every window pass; on a
mismatch the pass should stop and post "HASH MISMATCH" instead of picks. Every verify and lock is logged to
logs/freeze_verify.log; every lock is appended to FREEZE_LOCK_HISTORY.jsonl with the reason and the previous pins.
Read-only except for those three files. It never edits any pinned file.
"""
import glob, hashlib, json, os, sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
LOCK = os.path.join(HERE, 'FREEZE_LOCK.json')
HIST = os.path.join(HERE, 'FREEZE_LOCK_HISTORY.jsonl')
LOG = os.path.join(HERE, 'logs', 'freeze_verify.log')

PINNED = [
    # champion SOG model and the code that builds its inputs and predictions
    'features.py', 'model.py', 'predict.py', 'freeze.py', 'models/CURRENT', 'models/model_*.txt', 'models/model_*.json',
    'blocks_adj.py', 'models/blocks_adj.json',   # live opponent-blocking adjustment (user-approved 2026-12-18)
    # challenger
    'challenger/CHALLENGER', 'challenger/cfeatures.py', 'challenger/common.py', 'challenger/predict_challenger.py',
    'challenger/models/model_*.txt', 'challenger/models/model_*.json',
    # gates, evidence tests and the sheet that turns predictions into picks
    'shop_gate.py', 'shrink.py', 'recent_form.py', 'evidence.py', 'evidence_extra.py', 'att_signal.py',
    'role_check.py', 'lineup_age.py', 'apply_overrides.py', 'build_sheet.py', 'game_starts.py', 'window.py',
    # models_extra forward picks (points, saves, puckline)
    'models_extra/common.py', 'models_extra/train_and_backtest.py', 'models_extra/grade_shadow.py',
    'models_extra/backtest_results.json', 'models_extra/models/*.txt', 'models_extra/models/*.json',
]


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def current_files():
    out = {}
    for pat in PINNED:
        hits = sorted(glob.glob(os.path.join(HERE, pat)))
        if not hits:
            out[pat] = None                       # a pinned pattern with no file is itself a mismatch
        for p in hits:
            out[os.path.relpath(p, HERE)] = _sha256(p)
    return out


def model_name_checks():
    """models/CURRENT and challenger/CHALLENGER must name a model file whose own text hashes to that name."""
    bad = []
    for ptr, d in (('models/CURRENT', 'models'), ('challenger/CHALLENGER', 'challenger/models')):
        pp = os.path.join(HERE, ptr)
        if not os.path.exists(pp):
            bad.append(f'{ptr} missing'); continue
        h = open(pp).read().strip()
        mp = os.path.join(HERE, d, f'model_{h}.txt')
        if not os.path.exists(mp):
            bad.append(f'{ptr} names {h} but {d}/model_{h}.txt is missing'); continue
        got = hashlib.sha256(open(mp).read().encode()).hexdigest()[:10]
        if got != h:
            bad.append(f'{d}/model_{h}.txt text hashes to {got}, not {h}')
    return bad


def _log(msg):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, 'a') as f:
        f.write(f'{_now()} {msg}\n')


def verify():
    if not os.path.exists(LOCK):
        return False, f'missing {LOCK}'
    lock = json.load(open(LOCK))
    exp = lock['files']; got = current_files()
    bad = []
    for k in sorted(set(exp) | set(got)):
        if k not in exp:
            bad.append(f'{k}: new file, not in lock')
        elif k not in got:
            bad.append(f'{k}: missing')
        elif got[k] != exp[k]:
            bad.append(f'{k}: changed')
    bad += model_name_checks()
    if bad:
        return False, 'HASH MISMATCH: ' + '; '.join(bad)
    return True, f'ok ({len(exp)} files, lock written {lock["locked_utc"]})'


def lock(reason):
    if not reason.strip():
        sys.exit('lock needs a reason')
    bad = model_name_checks()
    if bad:
        sys.exit('refusing to lock: ' + '; '.join(bad))
    prev = json.load(open(LOCK)) if os.path.exists(LOCK) else None
    new = {'locked_utc': _now(), 'reason': reason, 'files': current_files()}
    if None in new['files'].values():
        sys.exit('refusing to lock, pattern with no file: ' + ', '.join(k for k, v in new['files'].items() if v is None))
    json.dump(new, open(LOCK, 'w'), indent=1, sort_keys=True)
    changed = sorted(k for k in new['files'] if not prev or prev['files'].get(k) != new['files'][k])
    with open(HIST, 'a') as f:
        f.write(json.dumps({'locked_utc': new['locked_utc'], 'reason': reason, 'changed': changed,
                            'previous_locked_utc': prev and prev['locked_utc']}) + '\n')
    _log(f'LOCK ({len(changed)} changed) {reason}')
    return new, changed


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'lock':
        n, ch = lock(' '.join(sys.argv[2:]))
        print(f'locked {len(n["files"])} files; {len(ch)} new or changed')
    else:
        ok, why = verify()
        _log(('OK ' if ok else 'FAIL ') + why)
        print(why)
        sys.exit(0 if ok else 1)
