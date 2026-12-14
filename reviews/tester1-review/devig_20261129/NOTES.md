# De-vig sensitivity, Pinnacle-matched sides Nov 5-28 (Tester1, 2026-11-29). Paper only; penaltyblog math copied, not installed.
Input: cp -a of nhl-sog/oddspapi_test/score/pinnacle_sides.csv (cmp ok), 893 scored sides (784 majority + 109 official skips).
Multiplicative reproduces Yinzer's fair_prob within 0.00015. Methods: multiplicative, additive, power, Shin (2-way).
Result: devig_summary.csv. Beat-rate moves 3-7%, average EV moves at most 0.3 points; every group stays about -5% to -7%.
6+ in band: 0 of 24 beat Pinnacle under every method. Conclusion unchanged: no edge over Pinnacle regardless of de-vig method.
