#!/usr/bin/env python3
"""Reconcile my week totals against Tester2's week_1130_1206.csv. Usage: python3 03_reconcile_t2.py"""
from common import *
T = pd.read_csv('/workspace/tester2-review/majority_losses_xcheck_20261206/week_1130_1206.csv', dtype={'date': str, 'list_id': str})
W = D[(D.date >= "20261130") & (D.date <= "20261206") & (D.agrees_n >= 5)].copy()
k = ['list_id', 'player', 'side', 'line']
j = W.merge(T[k + ['result', 'units', 'price', 'flags', 'pos']], on=k, how='outer', suffixes=('', '_t2'), indicator=True)
print(j._merge.value_counts().to_dict())
b = j[j._merge == 'both']
print("result diffs", (b.result != b.result_t2).sum(), "price diffs", (b.price != b.price_t2).sum(), "flags diffs", (b['flags'].fillna('') != b['flags_t2'].fillna('')).sum(), "pos diffs", (b.pos != b.pos_t2).sum())
W["miss1"] = (W.result == "L") & (abs(W.actual - W.line) == 0.5)
W["f"] = W['flags'].fillna('')
rows = [cell(W, "all"), cell(W[W.side == "OVER"], "OVER"), cell(W[W.side == "UNDER"], "UNDER")]
for ln in (1.5, 2.5, 3.5): rows += [cell(W[(W.line == ln) & (W.side == "OVER")], f"OVER {ln}"), cell(W[(W.line == ln) & (W.side == "UNDER")], f"UNDER {ln}")]
rows += [cell(W[W.f.str.contains("GAME4")], "GAME4"), cell(W[~W.f.str.contains("O25|HOT|MODEL_AHEAD|GAME4")], "none of 4 flags"),
         cell(W[W.in_band.astype(str) == "True"], "in band"), cell(W[W.in_band.astype(str) == "False"], "outside band"),
         cell(W[(W.price_source == "dk") & W.price.between(-125, -110)], "DK -110..-125")]
R = pd.DataFrame(rows); R.to_csv("t03_reconcile_t2.csv", index=False); print(R.to_string(index=False))
L = W[W.result == "L"]
print("losses", len(L), "lost by 1 shot", int(W.miss1.sum()), "(actual-line = 0.5)")
print(L.assign(m=(L.actual - L.line).abs()).groupby("m").size().to_dict())
