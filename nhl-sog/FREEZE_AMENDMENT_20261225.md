# Freeze Amendment — 2026-12-25

Approved by owner (yinzerduck) on 2026-12-25 PT. Re-locks `FREEZE_LOCK.json` after four targeted operational/labeling fixes (no model weights, features, or live gating rules changed):

1. **#4 Blocking label (`predict.py`)**: Stamp `model_hash` as `c3ab760178+blk` for slates on or after `2026-12-19` (when the live opponent shot-blocking adjustment took effect), keeping `mu_raw` intact and leaving pre-Dec-19 labels as `c3ab760178`.
2. **#5 Challenger stale flag (`challenger/predict_challenger.py` + `challenger/fetch_team.py`)**: Replaced the dead `stats/rest/en/team/summary` game pull with incremental `api-web.nhle.com/v1/score/{date}` updates, and replaced the extra network stale check with a local data-freshness comparison of `challenger/team_games.pkl` max date against `data/s2026.pkl` max game date (`< iso`).
3. **#6 Neutral-site game matching (`predict.py` + `models_extra/puckline/score_today.py`)**: Matched ESPN captures to NHL API games on `(date, frozenset({team_a, team_b}))` using the NHL API's official home/away designation so neutral-site home-team disagreements (e.g. Dec 20 CHI vs OTT) never drop a game.
4. **#8 Post-puck-drop extra-model labeling (`models_extra/grade_shadow.py`)**: Relabeled post-puck-drop shadow rows (`written_before_start != True`) as `post_puck_drop_non_forward` and excluded them from forward totals and the 100-side bar.

## Amended Locked Files (before / after)
```
predict.py before_sha256= b47a36aa44bd1e39d1e4eb4705d5a08ebc0897a2734925fb0ac3cd1425ace662 after_sha256= c82487dc9109c28988cabc0c55c349e549f7f7ced48cf41a9a3675de3cd0cfe7 after_sha1= e5ad1cec863a35b92ce6431fe4b499f9ac9f0d96
challenger/predict_challenger.py before_sha256= 67104290e11942581333979155dbd66fd38144d4dd01189e8ea7ed29d047c5c0 after_sha256= 9824075319d3baad216d2698594f34b8b3dd82f0561ac63dddda4b93a1620b31 after_sha1= 4138cdce7d0dcd67b5110383c270897122aaaa1c
models_extra/grade_shadow.py before_sha256= 39c2db8b1bc0d05d51bdbe5ac9448842b9d93b54e1dcdf6ecf08b3be20d28b77 after_sha256= f3fe4edc6b93f548cba2d8327250ca779348c479728b04bfe1c0b03c696bff61 after_sha1= 39f528cae0e53311c30e10f5ce7eeff7c8e9935a
```
