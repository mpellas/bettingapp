# Freeze amendment 2027-01-01: evidence.py season-start filter (operator precedence)

Approved by Mike in chat on 2027-01-01, 8:09 AM PT ("Approve").

Scope: one expression in evidence.py season_toi(). The 7 votes, their thresholds, the model, the features and the
card rule are unchanged.

Bug: `g[g.gameDate >= A if month >= 9 else B]` parses as `g[(g.gameDate >= A) if month >= 9 else B]`. For September
to December dates it is a row filter (correct). For January to August dates it indexes the frame with the string
'<year-1>-09-01', which raises KeyError. build_sheet.py catches that and writes empty vote columns (sig_*, agrees_n) for
every side ("evidence columns skipped: '2026-09-01'"), and evidence_extra then fails too ("cannot access local variable
'A'"). So from Jan 1 no side can reach 5 of 7 and every card is NO BETS. First seen on the 2027-01-01 7:33 AM PT pass
(FLA@NSH); every earlier pass this season was in Sep to Dec, so none was affected.

Fix: parenthesize the conditional, so January to August dates filter from Sep 1 of the previous year, as intended:
`g[g.gameDate >= (A if month >= 9 else B)]`.

Freeze lock: only the evidence.py entry in FREEZE_LOCK.json was re-pinned (plus locked_utc and reason), via
`verify_freeze.py lock`, which appended FREEZE_LOCK_HISTORY.jsonl. verify_freeze.py after the re-pin: "ok (56 files)".

## Hashes
```
evidence.py before_sha256= f9b4c1d34e0ed1146c4941d18143a3e2a77b894fe8bc26ef8ba0f7da65c6db95 before_sha1= 6c62a4f7ec8338221d3c0b0b69c6ff613676a91c
evidence.py after_sha256=  00550291a364675420bd482ccb3c7ecc95077c4b6e5e463e53b8e69522d63914 after_sha1=  97c766a360befaa9d2c6b5934d8134f057af1042
```

## Verification (scratch copy of the pipeline state; live files untouched)
- Rebuilt the 2027-01-01 7:33 pass sheet (book_display.py build) from the saved pass files with the fixed evidence.py:
  0 of 30 sides with empty votes (was 30 of 30), no "evidence columns skipped" line.
- select_card.py on the rebuilt sheet: 1 shots side (Matthew Tkachuk OVER 2.5, 6 of 7, model +7.1 pts).
- ops/actions/pass_audit.py on the rebuilt pass: every check PASS; all 7 votes match the independent rebuild
  (research/kit/votes.py, whose own season-start line was already correct).
- Sep to Dec dates take the same branch as before, so earlier passes are unaffected.

Also in the same commit (not pinned): ops/actions/pass_audit.py no longer crashes on an empty agrees_n (it logged
"audit: FAIL" with no reasons and wrote no audit file at 7:33).

## Full unified diff of evidence.py
```diff
diff --git a/nhl-sog/evidence.py b/nhl-sog/evidence.py
index 7b8b48c..e660124 100644
--- a/nhl-sog/evidence.py
+++ b/nhl-sog/evidence.py
@@ -42,7 +42,7 @@ def lineup_info(cap_dir, event, player):
     return info
 def season_toi(nhl_id, date_iso, logs):
     g = logs[(logs.playerId == nhl_id) & (logs.gameDate < date_iso)]
-    cur = g[g.gameDate >= f'{date_iso[:4]}-09-01' if int(date_iso[5:7]) >= 9 else f'{int(date_iso[:4])-1}-09-01']
+    cur = g[g.gameDate >= (f'{date_iso[:4]}-09-01' if int(date_iso[5:7]) >= 9 else f'{int(date_iso[:4])-1}-09-01')]
     if len(cur) >= MIN_SEASON_G: return cur.timeOnIcePerGame.mean() / 60
     return np.nan  # 2026-10-20: no last-30 fallback (it is mostly last season early on) -> no vote
 def score_side(r, side, chal_p=None, lineup=None, veto=None, s_toi=None):
```
