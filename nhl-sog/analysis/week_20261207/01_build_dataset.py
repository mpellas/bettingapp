#!/usr/bin/env python3
"""Rebuild the analysis dataset (READ ONLY on pipeline files). Output: dataset.csv in this folder.
Joins majority/graded_sides.csv (results, posted price, units) to the frozen list-time sheets (sig_* tests, model_mu, recent_mu, etc.)
and to the game log (position, team, home/away). Flags (O25/HOT/MODEL_AHEAD/GAME4/CLEAN) recomputed with majority_flags.compute_flags
for every date incl. Dec 6 (the ledger only carries flags from Dec 7). Usage: python3 01_build_dataset.py"""
import os, sys, glob, re
ROOT = "/workspace/nhl-sog"
os.chdir(ROOT); sys.path.insert(0, ROOT + "/majority")
os.environ["MAJ_FLAGS_ALL"] = "1"
import numpy as np, pandas as pd
import grade_majority as gm, majority_flags as mf
OUT = ROOT + "/analysis/week_20261207"
os.chdir(ROOT)
led = pd.read_csv("majority/graded_sides.csv", dtype={"date": str, "list_id": str})
led = led[led.date <= "20261206"].copy()
days = sorted(led.date.unique())
passes, _ = gm.discover_passes(days)
info = mf.player_info()
chunks = []
for d, hhmm, sheet in passes:
    if not sheet: continue
    df = pd.read_excel(sheet)
    if "agrees_n" not in df.columns: continue
    df = df[df.agrees_n.notna() & (df.agrees_n >= 4)].copy()
    if df.empty: continue
    df["list_id"] = f"{d}_{hhmm}"
    df["side"] = df.side.astype(str).str.upper(); df["line"] = df.line.astype(float)
    df["player"] = df.player.astype(str).str.strip(); df["game"] = df.game.astype(str).str.strip()
    df = df.drop_duplicates(["player", "side", "line", "game"])
    # nhl_id from ledger for flag pos lookup
    idm = led[led.list_id == f"{d}_{hhmm}"][["player", "side", "line", "game", "nhl_id"]].drop_duplicates(["player", "side", "line", "game"])
    df = df.merge(idm, on=["player", "side", "line", "game"], how="left")
    df = mf.compute_flags(df, info)           # flags at list time, pass-level GAME4
    df["pass_hhmm"] = hhmm
    keep = [c for c in df.columns if c.startswith("sig_") or c in ("list_id", "player", "side", "line", "game", "model_mu", "recent_mu", "gap_model_minus_recent",
            "gap_model_to_line", "gap_recent_to_line", "p_model", "p_recent", "p_novig", "p_blend", "p_shrunk", "last5_shots", "status", "agrees_all_n", "tests_all_n",
            "pos", "team", "flags", "clean", "game_sides_5p", "pass_hhmm", "flag_shop_ok", "flag_slot_veto", "flag_lineup_gate", "flag_thin_edge", "fliff_shop_at")]
    chunks.append(df[keep])
sh = pd.concat(chunks, ignore_index=True)
m = led.drop(columns=[c for c in ("pos", "flags", "clean", "game_sides_5p") if c in led.columns]).merge(
    sh, left_on=["appeared_on" if False else "list_id", "player", "side", "line", "game"], right_on=["list_id", "player", "side", "line", "game"], how="left", suffixes=("", "_sh"))
print("ledger rows", len(led), "merged", len(m), "no sheet match", m.model_mu.isna().sum())
# home/away via game log + team-name map
g = pd.read_pickle("data/s2026.pkl")
gi = g.drop_duplicates("gameId")[["gameId", "teamAbbrev", "opponentTeamAbbrev", "homeRoad"]]
home = {r.gameId: (r.teamAbbrev if r.homeRoad == "H" else r.opponentTeamAbbrev) for r in gi.itertuples()}
away = {r.gameId: (r.opponentTeamAbbrev if r.homeRoad == "H" else r.teamAbbrev) for r in gi.itertuples()}
name2ab = {}
for r in led.drop_duplicates("gameId").itertuples():
    if r.gameId in home and " at " in r.game:
        a, h = r.game.split(" at ")
        name2ab.setdefault(h.strip(), home[r.gameId]); name2ab.setdefault(a.strip(), away[r.gameId])
def ha(r):
    if " at " not in r.game: return ""
    a, h = [x.strip() for x in r.game.split(" at ")]
    if r.team == name2ab.get(h): return "H"
    if r.team == name2ab.get(a): return "A"
    return ""
m["home_away"] = m.apply(ha, axis=1)
m["opp"] = m.apply(lambda r: (name2ab.get(r.game.split(" at ")[0].strip()) if r.home_away == "H" else name2ab.get(r.game.split(" at ")[1].strip())) if r.home_away else "", axis=1)
m["last5"] = m.last5_shots
m["hits5"] = [sum((x > ln) if s == "OVER" else (x < ln) for x in mf.parse_last5(v)) for v, ln, s in zip(m.last5_shots, m.line, m.side)]
m["dow"] = pd.to_datetime(m.date).dt.day_name()
m.to_csv(OUT + "/dataset.csv", index=False)
print(m.shape, m.date.min(), m.date.max(), "home_away blank", (m.home_away == "").sum())
