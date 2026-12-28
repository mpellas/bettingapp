# NHL SOG week analysis, list dates Nov 30 - Dec 6 2026 (paper only, read-only on pipeline files)
Rebuild order (each is one command, run from this folder):
1. `python3 01_build_dataset.py` -> dataset.csv (graded_sides.csv + frozen sheets + recomputed flags + home/away; flags match flags_insample_20261205.csv on all 1,278 shared rows)
2. `python3 06_extra_features.py` -> dataset2.csv (opp/team shots pace, PP/TOI change, strictly prior games); `python3 07_trend_tables.py` -> dataset3.csv + t07
3. `python3 03_reconcile_t2.py` -> t03 (reconciliation vs Tester2 week_1130_1206.csv)
4. `python3 04_shadow_rule.py` -> t04_shadow_rule.csv (Tester2 rule backtest)
5. `python3 05_scan.py` -> t05_scan_all_cells.csv (single-feature scan, discovery Nov5-29 vs week + luck null)
6. `python3 08a_homeaway_resid.py` -> t08a, t08b (home/away residuals and records)
7. `python3 09_nearmiss_price_pos_tests.py` -> t09a near-miss, t09b price/pos/per-test
8. `python3 10_four_of_seven.py` -> t10 (4-of-7 list cells)
9. `python3 11_saves_puckline.py` -> t11a (saves shadow + pregame + puck line)
(02_week_totals_flags.py -> t02 is the flag re-read; Tester1 owns that now.)
Units: 1u risk at the posted price (Fliff if offered, else DK), recomputed from price+result on every row; void = 0.
