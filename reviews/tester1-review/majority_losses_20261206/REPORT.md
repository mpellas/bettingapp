# 5+ of 7 NHL SOG losses, Nov 29-Dec 5 (with full-history check from Nov 5)
Source: copy of nhl-sog/majority/graded_sides.csv (1,278 rows) joined to sheets/*_picks.xlsx (100% matched). Scripts: join.py, analyze.py, rules.py.
Last week 5+: 40-30, +0.78u (in band 21-21, -0.87u). Full 5+: 207-166, -5.29u.
Flags (picked after looking at ~40 cuts, so treat as hypotheses):
- hot5 (side hit in 4-5 of last 5 games): all 53-56 -21.81u (in band 19-38 -23.05u); both halves negative, both OVER and UNDER.
- model>recent (model mean beats recent mean by >0.3 toward the side): 27-37 -15.20u; both halves negative.
- OVER 2.5: 32-42 -12.08u; both halves negative.
- None of the three: 106-58 +26.32u; in band 71-34 +30.30u (Nov5-19 +16.14u, Nov21-Dec5 +14.16u).
Last week: flagged 18-17 -3.65u, clean 22-13 +4.43u; 17 of 30 losses flagged.
Proposal: display-only flags on 5+ lists, tracked forward on paper; no card or frozen-file change.
