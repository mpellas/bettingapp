#!/usr/bin/env python3
"""Display-only flags for NHL SOG majority-list sides (paper only; added 2026-12-06, user-approved in the Betting App room).

Flags (definitions = Tester1/Tester2 rebuilds, majority_losses_20261206):
  O25          side is OVER 2.5 (tag shows (F) forward or (D) defense)
  HOT          the side already hit in 4 or 5 of the player's last 5 games (sheet column last5_shots vs the line)
  MODEL_AHEAD  model_mu beats recent_mu by more than 0.3 in the side's direction (sheet columns, 2-decimal as written)
  GAME4        4 or more 5+ of 7 sides from the same game on the same list (pass)
  CLEAN        5+ of 7 side with none of O25 / HOT / MODEL_AHEAD (Tester1's clean-list paper track)
Nothing here gates, changes or re-prices a pick. Every input is already on the frozen sheet written at list time,
so flags computed here at list time and at grading time are identical. Forward tracking starts FLAG_FROM.

CLI (text tag for a list; also appends the list-time record to majority/flags_log.csv for dates >= FLAG_FROM):
  python3 majority/majority_flags.py YYYYMMDD [HHMM]        every pass of that date with a sheet (or just that HHMM)
  python3 majority/majority_flags.py YYYYMMDD --preview     print only, never write a file (any date)
Writes picks/<date>_<HHMM>_majority_flags.txt. No network, no credits, no frozen file touched.
"""
from __future__ import annotations
import os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FLAG_FROM = "20261207"
FLAGS_LOG = os.path.join(HERE, "flags_log.csv")
FLAG_COLS = ["pos", "flags", "clean", "game_sides_5p"]


def parse_last5(v):
    out = []
    for x in str(v).split(","):
        x = x.strip()
        if x.replace(".", "").isdigit():
            out.append(float(x))
    return out


def player_info() -> pd.DataFrame:
    """nhl_id -> (pos F/D, team abbrev) from the latest game-log row (read-only)."""
    g = pd.read_pickle(os.path.join(ROOT, "data", "s2026.pkl"))
    last = g.sort_values("gameDate").drop_duplicates("playerId", keep="last").set_index("playerId")
    info = pd.DataFrame({"pos": np.where(last.positionCode == "D", "D", "F"), "team": last.teamAbbrev}, index=last.index)
    return info


def compute_flags(df: pd.DataFrame, info: pd.DataFrame | None = None) -> pd.DataFrame:
    """df: one pass's sheet rows with agrees_n >= 4 and columns game, side, line, agrees_n, model_mu, recent_mu,
    last5_shots, nhl_id (optional). Returns df with pos, team, flags (comma string), clean, game_sides_5p added."""
    df = df.copy()
    info = player_info() if info is None else info
    nid = pd.to_numeric(df.get("nhl_id"), errors="coerce") if "nhl_id" in df else pd.Series(np.nan, index=df.index)
    df["pos"] = nid.map(info["pos"]).fillna("") if len(info) else ""
    df["team"] = nid.map(info["team"]).fillna("") if len(info) else ""
    over = df.side.astype(str).str.upper() == "OVER"
    line = df.line.astype(float)
    hits = []
    for v, ln, o in zip(df.get('last5_shots', pd.Series('', index=df.index)), line, over):
        xs = parse_last5(v)
        hits.append(sum((x > ln) if o else (x < ln) for x in xs))
    hot = np.array(hits) >= 4
    gap = (df.model_mu.astype(float) - df.recent_mu.astype(float)).values
    ahead = np.where(over.values, gap, -gap) > 0.3
    o25 = over.values & (line.values == 2.5)
    five = df.agrees_n.astype(int) >= 5
    n5 = five.groupby(df.game.astype(str).str.strip()).transform("sum")
    game4 = (n5 >= 4).values
    df["game_sides_5p"] = n5.astype(int).values
    flags, clean = [], []
    for i in range(len(df)):
        f = []
        if o25[i]:
            f.append("O25(" + (df.pos.iloc[i] or "?") + ")")
        if hot[i]:
            f.append("HOT")
        if ahead[i]:
            f.append("MODEL_AHEAD")
        c = bool(five.iloc[i]) and not (o25[i] or hot[i] or ahead[i])
        if game4[i]:
            f.append("GAME4")
        flags.append(",".join(f)); clean.append(c)
    df["flags"] = flags
    df["clean"] = clean
    return df


def tag_text(flags: str, clean: bool, agrees_n: int) -> str:
    parts = []
    if flags:
        parts.append("flags: " + ", ".join(flags.split(",")))
    if clean:
        parts.append("CLEAN")
    if int(agrees_n) < 5:
        parts.append("4 of 7: logged only, not a lean")
    return "[" + "; ".join(parts) + "]" if parts else "[no flags]"


def _is_o15(r, day: str) -> bool:
    return day >= "20261223" and int(r["agrees_n"]) >= 5 and str(r["side"]).upper() == "OVER" and abs(float(r["line"]) - 1.5) < 1e-6


def _fmt(r, day: str = "") -> str:
    team = f" ({r['team']})" if r.get("team") else ""
    price = f", DK {r['dk_price']:+.0f}" if pd.notna(r.get("dk_price")) else ""
    hl = "[O1.5 HIGHLIGHT] " if _is_o15(r, day) else ""
    return (f"- {hl}{r['player']}{team} {r['side']} {r['line']:g}, {r['game']}, {int(r['agrees_n'])} of 7{price} "
            + tag_text(r["flags"], r["clean"], r["agrees_n"]))


def main(argv):
    import grade_majority as gm            # import only; it chdirs to ROOT
    preview = "--preview" in argv
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print(__doc__); return 2
    day = args[0]; only = args[1] if len(args) > 1 else None
    passes, _ = gm.discover_passes([day])
    info = player_info()
    wrote = 0
    for d, hhmm, sheet in passes:
        if not sheet or (only and hhmm != only):
            continue
        part = gm.sides_from_sheet(sheet, d, hhmm, gm.load_d_index(d), gm.load_fliff(d), flags_always=True)
        if part is None or part.empty:
            continue
        part = part.sort_values(["game", "agrees_n", "player"], ascending=[True, False, True])
        lines = [f"Majority list {d}_{hhmm}: display-only flags (O25 = OVER 2.5, HOT = hit 4-5 of last 5, MODEL_AHEAD = model > recent by 0.3+, "
                 f"GAME4 = 4+ sides from one game; CLEAN = 5+ with none of O25/HOT/MODEL_AHEAD). Not gates; forward tracking from {FLAG_FROM[:4]}-{FLAG_FROM[4:6]}-{FLAG_FROM[6:]}.", ""]
        if d >= "20261223":
            o15 = part[(part.agrees_n >= 5) & (part.side.str.upper() == "OVER") & (part.line.astype(float).sub(1.5).abs() < 1e-6)]
            lines.append(f"O1.5 majority highlight (5+ of 7, OVER 1.5, display only): {len(o15)} sides")
            if len(o15):
                for _, r in o15.iterrows():
                    band_tag = "in band" if (pd.notna(r.get("dk_price")) and float(r["dk_price"]) >= -150) else "outside band"
                    lines.append(_fmt(r, d) + f" ({band_tag})")
            else:
                lines.append("- none")
            lines.append("")
        for title, sub in (("5 or more of 7", part[part.agrees_n >= 5]), ("4 of 7 (logged only, not a lean)", part[part.agrees_n == 4])):
            lines.append(f"{title}: {len(sub)} sides")
            lines += [_fmt(r, d) for _, r in sub.iterrows()]
            lines.append("")
        txt = "\n".join(lines)
        print(txt)
        if preview:
            continue
        out = os.path.join(ROOT, "picks", f"{d}_{hhmm}_majority_flags.txt")
        if d >= FLAG_FROM:
            open(out, "w").write(txt)
            rec = part[["date", "list_id", "game", "gameId", "nhl_id", "player", "side", "line", "agrees_n", "pos", "flags", "clean", "game_sides_5p"]].copy()
            rec["logged_utc"] = pd.Timestamp.now("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
            old = pd.read_csv(FLAGS_LOG, dtype={"date": str, "list_id": str}) if os.path.exists(FLAGS_LOG) else None
            if old is not None and len(old):
                done = set(zip(old.list_id, old.player, old.side, old.line))
                rec = rec[[k not in done for k in zip(rec.list_id, rec.player, rec.side, rec.line)]]
                rec = pd.concat([old, rec], ignore_index=True)
            rec.to_csv(FLAGS_LOG, index=False); wrote += 1
            print(f"[wrote {out}; logged to {FLAGS_LOG}]")
        else:
            print(f"[{d} is before {FLAG_FROM}: printed only, nothing written]")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    sys.exit(main(sys.argv[1:]))
