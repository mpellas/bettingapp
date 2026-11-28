import json, glob
from pathlib import Path
import pandas as pd
import numpy as np

NFL = Path("/workspace/nfl-props")
PF = Path("/workspace/props-finder")

print("=== 1. INACTIVES CHECK ===")
for sub in sorted((NFL / "data/snapshots_inactives").iterdir()):
    if sub.is_dir():
        fs = sorted(f.name for f in sub.iterdir())
        print(f"  snapshots_inactives/{sub.name}: {len(fs)} files (sample: {fs[:2]})")
b2 = (PF / "analysis/nov01/build_nov01_v2.py").read_text()
for i, line in enumerate(b2.splitlines(), 1):
    if "inact" in line.lower():
        print(f"  build_nov01_v2.py L{i}: {line.strip()}")

print("\n=== 2. SHADOW-MODELLED LEDGER BREAKDOWN ===")
sm = pd.read_csv(PF / "analysis/shadow_modelled_ledger.csv")
for d, g in sm.groupby("slate_date"):
    w = (g["result"] == "win").sum()
    l = (g["result"] == "loss").sum()
    v = (g["result"] == "void").sum()
    u = g["units"].sum()
    print(f"  {d}: {w}-{l}-{v}v ({100*w/(w+l) if w+l else 0:.1f}%), {u:+.2f}u (n={len(g)})")

print("\nBy prob_bucket:")
for b, g in sm.groupby("prob_bucket"):
    w = (g["result"] == "win").sum()
    l = (g["result"] == "loss").sum()
    v = (g["result"] == "void").sum()
    u = g["units"].sum()
    print(f"  {str(b):8s}: {w}-{l}-{v}v ({100*w/(w+l) if w+l else 0:.1f}%), pred={100*g['model_p'].mean():.1f}%, {u:+.2f}u")

print("\nBy market:")
for m, g in sm.groupby("market"):
    w = (g["result"] == "win").sum()
    l = (g["result"] == "loss").sum()
    v = (g["result"] == "void").sum()
    u = g["units"].sum()
    print(f"  {m:15s}: {w}-{l}-{v}v ({100*w/(w+l) if w+l else 0:.1f}%), {u:+.2f}u")

print("\n=== 3. PRICE-SHOP V2 STATUS / SHARP COVERAGE ===")
for f in sorted((PF / "analysis/nov01").glob("all_sides_v2_*.csv")):
    if "evidence" in f.name or "dryrun" in f.name:
        continue
    d = pd.read_csv(f)
    sc = d["status"].value_counts().to_dict()
    sh = d["sharps"].fillna("").astype(str)
    both = (sh.str.contains("fanduel") & sh.str.contains("pinnacle")).sum()
    priced = d[d["book"].isin(["draftkings", "fliff"])]
    p_both = (priced["sharps"].fillna("").str.contains("fanduel") & priced["sharps"].fillna("").str.contains("pinnacle")).sum()
    print(f"  {f.name:36s}: total={len(d):3d}, dk/fliff={len(priced):3d}, both_FD_Pin(all)={both:3d}, both_FD_Pin(dk/fliff)={p_both:3d}, status={sc}")

print("\n=== 4. SPREAD MODEL RAW SNAPSHOT VERIFICATION ===")
sb_files = sorted(glob.glob(str(NFL / "data/snapshots/2026-11-26/scoreboard_*20261126T1441*.json")))
print(f"  scoreboard at 1441Z: {[Path(x).name for x in sb_files]}")
if sb_files:
    sb = json.loads(Path(sb_files[0]).read_text())
    for ev in sb.get("events", []):
        if ev.get("id") in ("401873081", "401873080", "401873082"):
            comp = ev["competitions"][0]
            odds = comp.get("odds", [])
            dk = [o for o in odds if "draft" in str(o.get("provider", {}).get("name", "")).lower() or str(o.get("provider", {}).get("id")) == "100"]
            print(f"    event {ev['id']} ({ev.get('shortName')}): date={ev.get('date')}, odds_count={len(odds)}")
            if dk:
                o = dk[0]
                print(f"      spread={o.get('spread')}, details={o.get('details')}, homeSpreadOdds={o.get('homeTeamOdds', {}).get('spreadOdds')}, awaySpreadOdds={o.get('awayTeamOdds', {}).get('spreadOdds')}")
                print(f"      pointSpread={o.get('pointSpread')}")
