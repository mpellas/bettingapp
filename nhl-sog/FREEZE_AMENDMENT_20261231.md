# Freeze amendment 2026-12-31: predict.py archived-snapshot fallback

Approved by yinzerduck in the Betting App room on 2026-12-31 (reply "3) approved" to Tester2's proposal).

Scope: input-file selection only. The model, features, thresholds and scoring in predict.py are unchanged.

Change: predict.py used to read only the live snapshot captures/<folder>/<event>_<TAG>.json for each game. Now, when that
live file is missing, unreadable or has no SOG lines, or (window passes only) was captured after the pass time NOW (the
Dec 14 "snapshot newer than now" race), the game uses the newest archived snapshot
captures/<folder>/archive/<event>_<TAG>_HHMMSS.json that is readable, has SOG lines and (window passes) was captured at or
before NOW. In every other case the live file is used exactly as before. Each fallback prints a line starting
"SNAPSHOT FALLBACK:" to stdout; window_pass.sh tees that into logs/window_<date>_<HHMM>.log, and when predict.py is run
outside window_pass.sh it appends the same line to that pass log itself.

Freeze lock: only the predict.py entry in FREEZE_LOCK.json was re-pinned (plus locked_utc and reason). No other pinned
file changed. Backups: predict.py.bak_20261231_q3, FREEZE_LOCK.json.bak_20261231_q3, FREEZE_LOCK_HISTORY.jsonl.bak_20261231_q3.

## Hashes
```
predict.py before_sha256= c82487dc9109c28988cabc0c55c349e549f7f7ced48cf41a9a3675de3cd0cfe7 before_sha1= e5ad1cec863a35b92ce6431fe4b499f9ac9f0d96
predict.py after_sha256=  fa4dfab9033a0ad0447a165474ac1ac41c789d5f5aa7cb9dc05e03d16ce15c29 after_sha1=  1d0ef4d4a014bb1147e6f29cee6358c195710fff
```
FREEZE_LOCK.json pins sha256. verify_freeze.py after the re-pin: "ok (56 files, lock written 2026-12-31T14:44:53+00:00)".

## Verification (scratch copy /workspace/q3_20261231/scratch_nhl; live files untouched)
- Full-slate runs, original vs patched predict.py, --out elsewhere: 20261229 (186 lines) and 20261230 (82 lines) CSV outputs byte-identical, no fallback used.
- Window pass 20261230 15:31 PT (--now 2026-12-30T15:31:05-08:00, main picks file restored to its pre-15:31 state): the live TOR@LAK D snapshot
  had been refreshed at 16:26 PT, so the patched code fell back to archive/401893034_D_233058.json; picks/20261230_D_1531.csv and
  picks/20261230_D.csv came out byte-identical to the saved files.
- Same pass with the live TOR@LAK D file removed in the scratch copy: fallback "live snapshot missing" to the same archive file;
  both output files byte-identical to the saved ones. The original predict.py in that state printed NO_WINDOW_GAMES.

## Full unified diff of predict.py
```diff
--- predict.py.bak_20261231_q3	2026-12-25 16:35:24.941427619 -0800
+++ predict.py	2026-12-31 06:43:17.256066510 -0800
@@ -10,7 +10,7 @@
   --now ISO    -> testing: pretend it is this time (UTC if no offset).
 History is always cut at games before the slate date (gameDate < date), so a re-run after the games is point-in-time (no lookahead).
 --out writes elsewhere (used by audit/rebuild_stale.py for the rebuilt Oct 12-16 set; never overwrites the logged D files)."""
-from features import *; import requests,re
+from features import *; import requests,re,os
 from scipy import stats
 if len(sys.argv)<2 or not re.fullmatch(r'\d{8}',sys.argv[1]): print(__doc__); sys.exit(1)
 OUT=sys.argv.pop(sys.argv.index('--out')+1) if '--out' in sys.argv else None
@@ -41,7 +41,50 @@
 hist=load(); hist=hist[hist.gameDate<iso].reset_index(drop=True); rows=[]; lines=[]  # point-in-time cut (2026-10-17)
 MAIN=f'picks/{date}_{TAG}.csv'; DONE=set() if (OUT or RESCORE) else WN.existing_ids(MAIN)  # games already scored by an earlier pass
 kept_note=[]; win_note=[]
-for f in sorted(glob.glob(f'captures/*/*_{TAG}.json')):
+# 2026-12-31 (yinzerduck approved, input-file selection only): archived-snapshot fallback. The live snapshot of a game is
+# captures/<folder>/<event>_<TAG>.json. When that file is missing or unreadable, or (window passes) was captured after this
+# pass's NOW (the Dec 14 capture-refresh race: "snapshot newer than now"), the game uses the newest archived snapshot
+# captures/<folder>/archive/<event>_<TAG>_HHMMSS.json that is readable, has SOG lines and (window passes) was captured at or
+# before NOW. Otherwise the live file is used exactly as before. Model, features, thresholds and scoring are unchanged.
+def _snap_load(p):
+    try:
+        with open(p) as fh: return json.load(fh)
+    except Exception: return None
+def _snap_files():
+    live={}; arch={}
+    for p in glob.glob(f'captures/*/*_{TAG}.json'):
+        live[(os.path.dirname(p), os.path.basename(p)[:-len(f'_{TAG}.json')])]=p
+    for p in glob.glob(f'captures/*/archive/*_{TAG}_*.json'):
+        mm=re.fullmatch(rf'(.+)_{TAG}_(\d{{6}})\.json', os.path.basename(p))
+        if mm: arch.setdefault((os.path.dirname(os.path.dirname(p)), mm.group(1)), []).append(p)
+    out=[]
+    for k in sorted(set(live)|set(arch), key=lambda k: live.get(k) or min(arch[k])):
+        lp=live.get(k); d=_snap_load(lp) if lp else None; why=None
+        if lp is None: why='live snapshot missing'
+        elif d is None: why='live snapshot unreadable'
+        elif not d.get('sog_lines'): why='live snapshot has no SOG lines'
+        elif WINDOW and WN.ts(d['captured_utc'])>NOW: why='live snapshot newer than now'
+        if why:
+            best=None
+            for ap in arch.get(k, []):
+                ad=_snap_load(ap)
+                if not ad or not ad.get('sog_lines'): continue
+                if WINDOW and WN.ts(ad['captured_utc'])>NOW: continue
+                if best is None or WN.ts(ad['captured_utc'])>WN.ts(best[1]['captured_utc']): best=(ap, ad)
+            if best:
+                msg=(f"SNAPSHOT FALLBACK: {best[1].get('name')} ({k[0]}, event {k[1]}, tag {TAG}): {why}; using archived snapshot "
+                     f"{best[0]} captured {best[1]['captured_utc']} ({len(best[1]['sog_lines'])} SOG lines)")
+                print(msg)
+                try:  # pass log: window_pass.sh tees predict stdout into logs/window_<date>_<HHMM>.log, so append only when not run under it
+                    _par=open(f'/proc/{os.getppid()}/cmdline','rb').read().replace(b'\0',b' ').decode(errors='ignore')
+                    if 'window_pass.sh' not in _par:
+                        os.makedirs('logs', exist_ok=True)
+                        with open(f'logs/window_{date}_{HHMM}.log','a') as fh: fh.write(msg+'\n')
+                except Exception: pass
+                out.append(best[0]); continue
+        if lp: out.append(lp)
+    return out
+for f in _snap_files():
     d=json.load(open(f)); g=gm(d.get('home',''), d.get('away',''))
     if not g or g['startTimeUTC'][:10]!=d['start_utc'][:10] and g['startTimeUTC'][:16]!=d['start_utc'][:16]: continue
     if not d['start_utc'].startswith(iso) and pd.Timestamp(d['start_utc']).tz_convert('America/Los_Angeles').strftime('%Y%m%d')!=date: continue
```

## FREEZE_LOCK.json diff
```diff
--- FREEZE_LOCK.json.bak_20261231_q3	2026-12-25 16:36:06.609214909 -0800
+++ FREEZE_LOCK.json	2026-12-31 06:44:53.328261301 -0800
@@ -50,13 +50,13 @@
   "models_extra/models/saves_wf_2025.json": "852b3a5e9db2690c96e3877ee256b270f96032f02f56e534014ecc1fa76b8b76",
   "models_extra/models/saves_wf_2025.txt": "7de86b001594342579a8b4f03051f2a7f95786ed567376448eb6be24a1affb12",
   "models_extra/train_and_backtest.py": "36af260c204ef61a7db6df67d114c351b53f6ec31f9eb4973d9df70e1564b0fa",
-  "predict.py": "c82487dc9109c28988cabc0c55c349e549f7f7ced48cf41a9a3675de3cd0cfe7",
+  "predict.py": "fa4dfab9033a0ad0447a165474ac1ac41c789d5f5aa7cb9dc05e03d16ce15c29",
   "recent_form.py": "c996b52ca094ae8c4099d9bd6c2260ae86d59678b2445d2af1370b25e0816d30",
   "role_check.py": "e3673e966d72e22d54847aab4ad809e673c8666e3fc5e76cc04a1d931a35507a",
   "shop_gate.py": "6cb0f11da6d8c348f261bd73d9fcddd2847902bc302b17f6e7759958bdda8eb6",
   "shrink.py": "da4608bcdae5e4af429b5a36588c180dbf23577cde7d7176acaeb5f12997ff74",
   "window.py": "a9a84c0908f46daac9fd663ed47044dc3999d4899dc9c2358a0e84ff2bf23332"
  },
- "locked_utc": "2026-12-26T00:36:06+00:00",
- "reason": "user-approved Dec 25 2026: audit amendments #4 (+blk label), #5 (challenger local freshness), #6 (neutral-site frozenset matching), #8 (grade_shadow post_puck_drop_non_forward)"
+ "locked_utc": "2026-12-31T14:44:53+00:00",
+ "reason": "user-approved Dec 25 2026: audit amendments #4 (+blk label), #5 (challenger local freshness), #6 (neutral-site frozenset matching), #8 (grade_shadow post_puck_drop_non_forward); 2026-12-31 yinzerduck approved: predict.py archived-snapshot fallback (input-file selection only, model unchanged)"
 }
\ No newline at end of file
```
