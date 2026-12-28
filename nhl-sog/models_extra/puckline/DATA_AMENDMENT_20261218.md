# Data amendment, 2026-12-18 (user-approved in chat: "rebuild it")

The model files, RULES.md and every pinned file are unchanged. Only the source of `data/forward/team_all.pkl` changes.

- **Why:** `api.nhle.com/stats/rest/en/team/summary` returns HTTP 400 "Unsupported request" since about Dec 15. `grade_shadow.refresh_forward()` could no longer build `team_all.pkl`, so no forward evaluations exist for Dec 14–17. Those days stay empty; pregame picks can't be made after the fact.
- **New builder:** `build_team_all.py`.
  - Seasons 2021–2026 come from `challenger/team_games.pkl` (the same stats-API team rows, through Dec 13).
  - Later 2026 games come from api-web gamecenter boxscores.
  - Goals are the final score minus the shootout winner's +1, matching how the stats API counts them. Shots are team SOG.
- **Check 1, against the stats-API rows:** all 530 games through Dec 13. Goals were identical once shootouts were handled (41 shootout games). Shots were identical apart from 3 later NHL corrections (Dec 11–13 games).
- **Check 2, against the model's own logged evaluations:** I recomputed mu_home and mu_away for all 54 forward evaluations from Dec 5–13 in `forward_evals.csv`.
  - 47 matched within 0.001 goals.
  - 3 matched within 0.0005 once the team's most recent game was removed. The box's file had been missing that game when it scored.
  - 4 differ by 0.0025–0.025 goals, which fits later NHL corrections.
- **Running it:** `python3 models_extra/puckline/build_team_all.py` runs each morning (it re-pulls the last 3 days), then `score_today.py <DATE>` runs after each D capture, as before.
- **First run after the amendment:** 2026-12-18 4:46 PM PT. It evaluated ANA@MIN, CAR@COL and NYI@VGK, and made 0 picks.

## Dec 27, 2026 update (user-approved)

- The challenger data from Dec 14, 2026 onward includes the shootout winner's extra goal. The builder now uses shootout-adjusted api-web boxscores for all 2026 games from Dec 14 onward.
- The builder writes a separate `data/forward/puckline_team_all.pkl`, which the puckline model reads. The frozen saves and shadow refresh still overwrite the shared `data/forward/team_all.pkl` and no longer affect puckline data.
- The daily morning routine refreshes puckline data. A live scoring run also refreshes it if it hasn't been built yet that PT day, covering early passes.
- Models and RULES.md are unchanged.
