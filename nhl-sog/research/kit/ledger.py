"""Test ledger: one line per test run, so the multiple-testing count is honest. research/kit/LEDGER.csv is tracked.
log() is opt-in; selftest never writes it."""
import csv, datetime, os
from .paths import KIT

PATH = os.path.join(KIT, 'LEDGER.csv')
FIELDS = ['date', 'study', 'test', 'n', 'effect', 'z', 'cleared_bar', 'note']


def log(study, test, n, effect, z, note='', bar=3.0):
    new = not os.path.exists(PATH)
    with open(PATH, 'a', newline='') as f:
        w = csv.DictWriter(f, FIELDS)
        if new:
            w.writeheader()
        w.writerow(dict(date=datetime.date.today().isoformat(), study=study, test=test, n=n,
                        effect=f'{effect:.4g}', z=f'{z:.2f}', cleared_bar=abs(z) >= bar, note=note))


def count(study=None):
    if not os.path.exists(PATH):
        return 0
    with open(PATH) as f:
        return sum(1 for r in csv.DictReader(f) if study is None or r['study'] == study)
