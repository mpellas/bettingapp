# Shooter-level loss trends (2026-11-29)

Rebuild from the same local files (no API, no writes under nhl-sog):

```
python3 /workspace/yinzer-review/loss_trends_20261129/analyze_loss_trends.py
```

Optional: `NHL_SOG_ROOT=/path/to/nhl-sog LOSS_TRENDS_OUT=/path/to/out` to point elsewhere.

## Outputs

- `SUMMARY.md` — curated findings (not overwritten by a rebuild)
- `auto_summary.md` — machine summary written by the script
- `sides_official_card.csv` — 18 official FINAL CALL / card sides, with features
- `sides_majority.csv` — majority 4+ ledger plus joined shooter features
- `sides_inband.csv` — one model side per player-game-line, in-band only, locally graded
- `intersections.csv` — OVER 2.5 and related slices vs each group baseline
- `sides_all_sheets_unfiltered.csv` — one model side per player-game-line, before the in-band price filter
- `bucket_stats.csv` — W-L, win%, Wilson 95% interval, units, ROI for every bucket
- `highlights.csv` — buckets flagged as worse than the group baseline (may be empty)
- `repeat_losers.csv` — players with 2+ losses in a group, with W-L and sides

## Sources

- `/workspace/nhl-sog/graded/three_records_sides.csv`
- `/workspace/nhl-sog/majority/graded_sides.csv`
- `/workspace/nhl-sog/majority/shadow_volume.csv` (team fallback)
- `/workspace/nhl-sog/sheets/*_D_*_picks.xlsx`
- `/workspace/nhl-sog/picks/*_D_*.csv` and `*_GATE.csv` (features only; GATE/recent/verify skipped in D-index style reads)
- `/workspace/nhl-sog/fliff_prices/*.csv`
- `/workspace/nhl-sog/graded/YYYYMMDD.csv` and `/workspace/nhl-sog/shadow/s2026_live.pkl` (actuals / team)

Tester1 can rebuild from these raw files with the command above.

## One side per line

The scored sheets list both OVER and UNDER for each player-line. The in-band
group keeps a single side: a Fliff-check or DK-bet row when one exists,
otherwise the side with the larger model-minus-no-vig edge. Betting both
sides whenever both prices were in band is not a model test.
