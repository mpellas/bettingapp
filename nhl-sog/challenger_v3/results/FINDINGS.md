# challenger v3 history findings (Nov 29 2026; in-sample-ish for design, walk-forward fits)

- League level checked: 31.62 shots per team-game (2021-22) -> 27.35 (2026-27 through Nov 28).
- The champion is NOT running high on the mean: actual / champion mu = 1.011 on 12,243 skater-games since Oct 11
  (home 1.018, away 1.003). Layer A lowers mu about 3.5-5%, which leaves it about 5% low (actual / A mu = 1.052).
- A alone does not fix OVER 2.5. Over all 2.5 lines the champion's average P(over) is already right (0.435-0.438
  against 0.425-0.437 actual) and A pushes it too low (0.41). A does cut home OVER 2.5 picks (graded universe nv5:
  64 at -16.0u -> 17 at +4.5u), but only by under-predicting everyone, which moves the losses to home UNDER 1.5
  (265 at -14.6u -> 392 at -20.6u). On the 171 majority OVER 2.5 sides (42.1% hit), the champion said 48.6% and A says 46.2%.
- B vs C on home losses: B helps a little, C does not.
  Majority home sides side-logloss: champ 0.7011, AB 0.6981, AC 0.7021, ABC 0.6970, ABCD 0.6907 (lower is better).
  Home UNDER 1.5 nv5 picks: champ -14.6u, AB -9.3u, AC -13.8u, ABC -3.3u, ABCD +1.4u.
  But B re-adds home OVER 2.5 picks (AB 61 at -10.4u). Arena factors are small (0.96-1.03).
  Tester2's "home shots bunch tighter" idea is not what the panel shows: NB k home 16.8 vs away 19.3 (home slightly MORE
  spread). Home players reach 2+ shots more often than the model expects (B intercept +0.13 at >=2), which fits the home
  UNDER 1.5 losses; home OVER 2.5 losses are not explained by dispersion (selection and noise are likelier).
- D (line x lean patch toward the market) is the only layer that clearly helps; it acts like the v2 shrink.
  Graded Nov 5-28 (n=1722): logloss champ 0.6874, ABC 0.6860, ABCD 0.6816, DK no-vig 0.6834.
  In-band nv5: champ 448 picks 228-220 -9.8u; ABCD 206 picks 114-92 +14.8u (about one standard error, not significant).
