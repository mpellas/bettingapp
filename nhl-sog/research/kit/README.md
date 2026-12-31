# research/kit: shared test kit for the NHL shots model

One way to load data, score rules and features, and count tests, so every idea is judged on the same footing and in hours rather than days. Read-only on the pipeline: it never writes outside `research/kit/` (cache in `.cache/`, git-ignored; `LEDGER.csv` only when you call `ledger.log`).

Run everything from `nhl-sog/`. The self-test must pass before results are trusted:

```
python3 -m research.kit.selftest           # about 20 s
python3 -m research.kit.selftest --votes   # also rebuilds and checks the 7 votes (first run a few minutes, then cached)
```

It reproduces fixed-window results from the Dec 29–30 reviews:
- Over 1.5 at 5+ of 7: 243 sides, +8.0 pts.
- Model edge 4+: edge +2.8, CLV +0.24.
- Spread slope: 0.874.
- Pooled shot rate: coefficient 0.53, z 5.1.
- Rebuilt votes: 2,325 of 2,325 match the logged `agrees_n`.

## Data (`research.kit.data`)
| Function | What you get |
| --- | --- |
| `lines(since, until, statuses=('OK',), rebuilt=False)` | Graded lines. Includes outcome `actual`, `y` (over hit), DK no-vig at D `nv_over` and at close `nv_over_C`/`line_C`, `p_model_over`, `mu`, `week`, plus `pos`, team, opponent and home/road |
| `side_view(df, side)` | Per-side `hit`, `nv`, `pm`, `edge` (hit − nv), `model_edge` (pm − nv), `clv`. `side` is `'MODEL'` (side the champion favors), `'OVER'`, `'UNDER'` or a column name. `edge_cut=0.04` keeps model edge 4+ |
| `majority(since, until)` | 5+ of 7 list sides (first list each appeared on), with `side_view` columns |
| `votes()` | The 7 votes (`sig_champ` … `sig_move`) for every scored side, earliest pass, with outcomes. Rebuilt from the GATE snapshots |
| `logs(seasons)` | Skater game logs, 2021 on. Box layout (`data/s<yr>.pkl`) or public parquet |

## Stats (`research.kit.stats`)
Every interval is a game-clustered bootstrap (2,000 draws, seed 5); every GLM has cluster-robust errors by game.
- `boot(values, games)`: mean, 95% range and z. `boot_diff(a, b, games)` is the paired version (two models, same lines).
- `beyond_model(df, x)`: does `x` predict shots the model misses? Poisson, offset log(mu). Gives % per SD and z.
- `beyond_market(df, x)`: does `x` predict overs DK misses? Logistic, offset logit(nv_over). Gives points per SD and z.
- `logloss(p, y)`, `count_nll(mu, actual)`, `nb_over(mu, line)`.
  - `count_nll` compares two means with far more power than P(over) log loss.
- `rule_summary(sides)`: edge and CLV for a set of sides. `table(rows, cols)` turns them into markdown.

## Walk-forward (`research.kit.wf`)
`wf.predict(df, fit, score)` fits on all earlier weeks and scores each week out of sample. Use it for anything with a fitted parameter.

## Recipes
```python
from research.kit import data, stats, wf, ledger
L = data.lines()                                   # champion era, status OK

# 1. A rule: do these sides beat DK's fair price?
S = data.side_view(L, 'MODEL', edge_cut=0.04)
print(stats.rule_summary(S, 'model edge 4+'))

# 2. A feature: does x add anything beyond the model, and beyond DK?
L['x'] = ...                                       # built ONLY from data before each game
print(stats.beyond_model(L, 'x'), stats.beyond_market(L, 'x'))

# 3. A probability: out-of-sample log loss vs the champion and vs DK
L['p_new'] = wf.predict(L, fit=my_fit, score=my_score)
d = L[L.p_new.notna()]
print(stats.boot_diff(stats.logloss(d.p_new, d.y), stats.logloss(d.nv_over, d.y), d.gameId))

# 4. Record it
ledger.log('my_study', 'x beyond DK', n, effect, z, note='pre-declared in ...')
```

## Rules (from IDEAS.md; the kit makes them easy, not optional)
1. **Write the test down before running it:** inputs, exact definitions, sample, outcome. Count every variant.
2. **No look-ahead.** Inputs use only games strictly before the game's date. Fitted parameters use only earlier weeks (`wf`).
3. **Bar for an exploratory finding: |z| ≥ 3.** Anything that clears it earns a locked paper test (PREREG.md + FROZEN.sha1), not a change.
4. **Judge against the market, not break-even:** edge vs DK no-vig, CLV, log loss vs DK. ROI and price are out of scope.
5. **`graded/rebuilt/` is for fitting only,** never forward evidence.
6. **Log every test run** in `LEDGER.csv` (`ledger.log`), so the multiple-testing count stays honest.
