import hashlib, json, os, glob, subprocess
from pathlib import Path
import numpy as np
import pandas as pd
import yaml

NFL = Path("/workspace/nfl-props")
PF = Path("/workspace/props-finder")

def sha1_file(p: Path) -> str:
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def git_blob_sha1(repo: Path, rel: str) -> str:
    out = subprocess.check_output(["git", "hash-object", rel], cwd=repo, text=True).strip()
    return out

print("=" * 70)
print("1. FREEZE INTEGRITY")
print("=" * 70)
prereg_path = NFL / "prereg/prereg_2026_wk5-18_PUBLISHED_20261005.yaml"
prereg_sha1_file = (NFL / "prereg/prereg_2026_wk5-18_PUBLISHED.sha1").read_text().strip().split()[0]
prereg_actual_sha1 = sha1_file(prereg_path)
print(f"Prereg YAML sha1: actual={prereg_actual_sha1} expected={prereg_sha1_file} MATCH={prereg_actual_sha1 == prereg_sha1_file}")

with open(prereg_path) as f:
    prereg = yaml.safe_load(f)

pinned_commit = prereg["frozen_procedure"]["git_commit"]
print(f"Pinned commit: {pinned_commit}")
mismatches = 0
for rel, exp in prereg["frozen_procedure"]["file_sha1"].items():
    p = NFL / rel
    s1 = sha1_file(p)
    gb = git_blob_sha1(NFL, rel)
    ok = (s1 == exp) or (gb == exp)
    how = "sha1sum" if s1 == exp else ("git-blob" if gb == exp else "MISMATCH")
    if not ok:
        mismatches += 1
    print(f"  {rel:35s} exp={exp[:12]} sha1={s1[:12]} blob={gb[:12]} -> {how}")
print(f"Prereg file_sha1 mismatches: {mismatches} / {len(prereg['frozen_procedure']['file_sha1'])}")

# Check if any predict.py exists
predict_files = list(NFL.rglob("*predict*.py"))
print(f"predict*.py files in nfl-props: {[str(x.relative_to(NFL)) for x in predict_files]}")

# Check spread model freeze
sp_dir = NFL / "sidecars/spread_model"
with open(sp_dir / "prereg_2026_spread_PUBLISHED_20261124.yaml") as f:
    sp_prereg = yaml.safe_load(f)
sp_mismatches = 0
print("\nSpread model prereg file_sha1:")
for rel, exp in sp_prereg["file_sha1"].items():
    p = sp_dir / rel
    s1 = sha1_file(p)
    ok = (s1 == exp)
    if not ok:
        sp_mismatches += 1
    print(f"  {rel:30s} exp={exp[:12]} actual={s1[:12]} MATCH={ok}")
frozen_sha1_txt = (sp_dir / "models/FROZEN.sha1").read_text().strip().split()[0]
print(f"Spread FROZEN.sha1={frozen_sha1_txt} vs prereg config_sha1={sp_prereg['config_sha1']} MATCH={frozen_sha1_txt == sp_prereg['config_sha1']}")
print(f"Spread file_sha1 mismatches: {sp_mismatches}")

print("\n" + "=" * 70)
print("2. WEEKS 5-11 POOLED TRACK")
print("=" * 70)
track_dir = NFL / "data/track"
dfs = []
void_dfs = []
oos_dfs = []
bet_dfs = []
for wk in range(5, 12):
    pq = track_dir / f"2026_wk{wk:02d}.parquet"
    sj = track_dir / f"2026_wk{wk:02d}.summary.json"
    vf = track_dir / f"2026_wk{wk:02d}_voids.csv"
    of = track_dir / f"2026_wk{wk:02d}_out_of_scope.csv"
    bf = track_dir / f"2026_wk{wk:02d}_bets.parquet"
    df = pd.read_parquet(pq)
    df["week_file"] = wk
    dfs.append(df)
    meta = json.loads(sj.read_text()) if sj.exists() else {}
    vdf = pd.read_csv(vf) if vf.exists() and vf.stat().st_size > 0 else pd.DataFrame()
    if len(vdf):
        vdf["week_file"] = wk
        void_dfs.append(vdf)
    odf = pd.read_csv(of) if of.exists() and of.stat().st_size > 0 else pd.DataFrame()
    if len(odf):
        odf["week_file"] = wk
        oos_dfs.append(odf)
    if bf.exists():
        bdf = pd.read_parquet(bf)
        if len(bdf):
            bdf["week_file"] = wk
            bet_dfs.append(bdf)
    print(f"wk{wk:02d}: parquet_rows={len(df)}, summary_keys={list(meta.keys())[:8]}")

all_df = pd.concat(dfs, ignore_index=True)
print(f"\nCombined parquet columns ({len(all_df.columns)}): {list(all_df.columns)}")
print(f"Total rows across wk5-11 parquet: {len(all_df)}")
if "status" in all_df.columns:
    print("status value_counts:\n", all_df["status"].value_counts(dropna=False))
if "in_scope" in all_df.columns:
    print("in_scope value_counts:\n", all_df["in_scope"].value_counts(dropna=False))
if "void_reason" in all_df.columns:
    print("void_reason value_counts:\n", all_df["void_reason"].value_counts(dropna=False))
if "outcome" in all_df.columns:
    print("outcome value_counts:\n", all_df["outcome"].value_counts(dropna=False))

# Print one sample summary.json
s11 = json.loads((track_dir / "2026_wk11.summary.json").read_text())
print("\nSample wk11 summary.json:")
print(json.dumps(s11, indent=2)[:2000])
