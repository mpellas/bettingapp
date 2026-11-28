#!/usr/bin/env python3
"""Team shot volume -> individual SOG study.

Fit on 2021-2025 regular-season skater games; evaluate on 2026 (out of sample),
including official Nov 10 logs fetched into this folder only.

Does not modify nhl-sog pipelines, frozen models, or prereg files.
"""
from __future__ import annotations
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import pandas as pd
from lib_util import NHL, save_table
from lib_data import load_panel, add_asof_features, add_frozen_mu, estimate_k
from lib_q12 import share_stability, elasticity_and_variance
from lib_q3 import team_volume_predict, pass_through
from lib_q45 import load_graded_and_gates, backcheck, same_game_corr
from lib_figures import make_figures
from lib_report import write_report


def main():
    print("loading panel...")
    df, team = load_panel()
    print("  rows", len(df), "games", df.gameId.nunique(),
          "seasons", sorted(df.season.unique()),
          "nov10 games", df[df.gameDate == "2026-11-10"].gameId.nunique())
    print("as-of features...")
    df, team_f = add_asof_features(df, team)
    print("frozen mu (read-only)...")
    df, meta = add_frozen_mu(df)
    k_nb = estimate_k(df)
    print("  nb k (train, r10 mean):", round(k_nb, 3), "model k", meta.get("k"),
          "trained_through", meta.get("trained_through"))

    print("Q1 share stability...")
    stab, capture, share_vol, t_share = share_stability(df)
    save_table(stab, "q1_share_stability.csv")
    save_table(capture, "q1_share_by_volume_quintile.csv")
    save_table(share_vol, "q1_share_vs_volume_regression.csv")

    print("Q2 elasticity / variance...")
    var_tbl, coef_tbl, elas = elasticity_and_variance(df)
    save_table(var_tbl, "q2_variance_and_elasticity.csv")
    save_table(coef_tbl, "q2_ols_coefs.csv")

    print("Q3 team volume model...")
    team_pred, team_models, team_metrics, team_coefs = team_volume_predict(df, team)
    keep_cols = [c for c in team_pred.columns if c != "lg_sf"]
    save_table(team_pred[keep_cols], "q3_team_game_predictions.csv")
    save_table(team_metrics, "q3_team_volume_metrics.csv")
    save_table(team_coefs, "q3_team_volume_coefs.csv")

    print("Q3 pass-through...")
    df, pass_metrics, lin_coefs = pass_through(df, team_pred, elas, k_nb)
    save_table(pass_metrics, "q3_player_passthrough_metrics.csv")
    save_table(lin_coefs, "q3_player_linear_coefs.csv")

    print("Q4 back-check...")
    graded, gates, sheets = load_graded_and_gates()
    graded_m, rec, conflict = backcheck(graded, gates, sheets, df)
    save_table(graded_m, "q4_graded_sides_with_projections.csv")
    save_table(rec, "q4_backcheck_by_projector.csv")
    save_table(conflict, "q4_model_vs_volume_conflict.csv")

    print("Q5 same-game correlation...")
    icc_tbl, pairs, per_game = same_game_corr(df, graded_m)
    save_table(icc_tbl, "q5_icc_residuals.csv")
    save_table(pairs, "q5_majority_pairwise_corr.csv")
    save_table(per_game, "q5_majority_by_team_game.csv")

    print("figures...")
    make_figures(df, stab, capture, var_tbl, team_pred, team_metrics, pass_metrics, graded_m, icc_tbl, per_game)

    card = pd.read_csv(NHL / "card_decisions.csv")
    print("writing report...")
    ctx = (
        df, stab, capture, share_vol, var_tbl, elas,
        team_pred, team_models, team_metrics, team_coefs,
        df, pass_metrics, lin_coefs,
        graded_m, rec, conflict, icc_tbl, pairs, per_game,
        meta, k_nb, card,
    )
    path = write_report(ctx)
    print("wrote", path)

    print("\n========== COMPACT RESULTS ==========")
    print(stab[stab.role == "ALL"][["split", "icc", "lag1_corr", "mean_share", "mean_within_player_sd"]].to_string(index=False))
    print(var_tbl[var_tbl.role == "ALL"][["split", "r2_player_r10", "r2_ols_team", "r2_ols_both", "r2_inc_team_given_r10", "elasticity_team_given_r10", "elasticity_se"]].to_string(index=False))
    print(team_metrics.to_string(index=False))
    print(pass_metrics[pass_metrics.split.str.startswith("oos")][["split", "model", "n", "rmse", "r2", "brier_1.5", "brier_2.5"]].to_string(index=False))
    rec_s = rec[(rec.line == "all") & (rec.in_band == "all") & (rec.agree_def == "raw") & (rec.bucket.isin(["agrees", "disagrees", "all"]))]
    print(rec_s.to_string(index=False))
    print(conflict.to_string(index=False))
    print(pairs.to_string(index=False))


if __name__ == "__main__":
    main()
