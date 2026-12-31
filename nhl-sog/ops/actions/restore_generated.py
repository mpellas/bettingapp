"""Rebuild git-ignored generated datasets from the repo's public parquet export (data/manifest.csv.gz) when missing.

The box kept multi-season pickles under nhl-sog/models_extra/data/ (goalie, skater and team game logs for the paper
models). The Dec 28 export stored them as per-season parquet files under data/nhl/<season>/, listed in the manifest.
On a fresh runner, each missing pickle is rebuilt by concatenating its parquet parts in manifest order. Existing files
are never touched; the scripts' own refresh steps keep them current after that. Run from the repo root."""
import os, sys
import pandas as pd

PREFIXES = ('nhl-sog/models_extra/data/',)


def main():
    m = pd.read_csv('data/manifest.csv.gz')
    m = m[m.source_path.str.startswith(PREFIXES) & m.source_path.str.endswith('.pkl')]
    made, skipped = [], 0
    for src, g in m.groupby('source_path', sort=False):
        if os.path.exists(src):
            skipped += 1; continue
        parts = [p for p in dict.fromkeys(g.repository_path) if os.path.exists(p)]
        if not parts:
            print(f'restore_generated: no export parts for {src}', file=sys.stderr); continue
        df = pd.concat([pd.read_parquet(p) for p in parts], ignore_index=True)
        os.makedirs(os.path.dirname(src), exist_ok=True)
        df.to_pickle(src); made.append(f'{src} ({len(df)} rows from {len(parts)} file(s))')
    print(f'restore_generated: rebuilt {len(made)}, already present {skipped}')
    for x in made:
        print('  ' + x)


if __name__ == '__main__':
    main()
