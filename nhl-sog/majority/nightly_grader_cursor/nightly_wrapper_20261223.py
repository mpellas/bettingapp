
#!/usr/bin/env python3
"""Nightly majority-list grader wrapper. Paper only. Prints a room message only when newly graded 5+ SOG or saves sides exist."""
import csv, os, shutil, subprocess, sys, glob
from collections import defaultdict, Counter
from datetime import datetime

ROOT = "/workspace/nhl-sog"
os.chdir(ROOT)
DAY = datetime.now().strftime("%Y%m%d")
CUR = "majority/nightly_grader_cursor"
os.makedirs(CUR, exist_ok=True)

def snap(src, tag):
    ext = os.path.splitext(src)[1]
    dst = os.path.join(CUR, f"{tag}_{DAY}{ext}")
    if os.path.exists(src):
        shutil.copy2(src, dst)
    return dst

before = {
    "graded": snap("majority/graded_sides.csv", "graded.before"),
    "sv": snap("majority/shadow_volume.csv", "shadow_volume.before"),
    "shadow": snap("models_extra/shadow/forward_picks.csv", "shadow_forward.before"),
    "pre": snap("models_extra/saves_pregame/forward_picks.csv", "saves_pregame.before"),
    "last": snap("models_extra/shadow/last_run.txt", "last_run.before"),
    "flags": snap("majority/flags_forward_report.md", "flags_report.before"),
    "cv4": snap("challenger_v4/forward_summary.md", "challenger_summary.before"),
    "cv4log": snap("challenger_v4/forward_log.csv", "challenger_forward_log.before"),
}

def run(cmd, out=None, timeout=900):
    try:
        p = subprocess.run(cmd, shell=True, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        text = (p.stdout or "") + (p.stderr or "")
        rc = p.returncode
    except Exception as e:
        text = str(e)
        rc = 99
    if out:
        open(out, "w").write(text)
    return rc, text

notes = []
grade_script = "majority/grade_majority.py"
if not os.path.exists(grade_script):
    notes.append("grade_majority.py missing")
    grade_rc, grade_out = 99, ""
else:
    grade_rc, grade_out = run("python3 majority/grade_majority.py", os.path.join(CUR, f"grade_run_{DAY}.txt"))
    if grade_rc != 0:
        notes.append(f"grade_majority.py exit {grade_rc}")

sv_rc = None
if os.path.exists("majority/shadow_volume.py"):
    sv_rc, sv_out = run("python3 majority/shadow_volume.py", os.path.join(CUR, f"shadow_volume_run_{DAY}.txt"))
    if sv_rc != 0:
        notes.append(f"shadow_volume.py exit {sv_rc}")
else:
    sv_out = ""
    notes.append("shadow_volume.py missing")

flags_rc = None
if os.path.exists("majority/flags_report.py"):
    flags_rc, _ = run("python3 majority/flags_report.py", os.path.join(CUR, f"flags_run_{DAY}.txt"))
    if flags_rc != 0:
        notes.append(f"flags_report.py exit {flags_rc}")

cv_rc, _ = run(f"timeout 900 challenger_v4/run_nightly.sh >> logs/challenger_v4_{DAY}.log 2>&1 || true")
# the || true hides failure; check log tail
cv_log = f"logs/challenger_v4_{DAY}.log"
cv_note = "challenger_v4 ran"
if os.path.exists(cv_log):
    tail = open(cv_log, errors="replace").read()[-1500:]
    if "Traceback" in tail or "Error" in tail:
        notes.append("challenger_v4 log shows an error")
        cv_note = "challenger_v4 log shows an error"
else:
    notes.append("challenger_v4 log missing")

fr_rc, fr_out = run("python3 verify_freeze.py", os.path.join(CUR, f"freeze_{DAY}.txt"))
freeze_ok = fr_out.strip().splitlines()[-1].strip().startswith("ok") if fr_out.strip() else False
freeze_line = fr_out.strip().splitlines()[-1].strip() if fr_out.strip() else "no output"

def load(p):
    if not p or not os.path.exists(p):
        return []
    with open(p, newline="") as f:
        return list(csv.DictReader(f))

def gkey(r):
    return (r.get("date",""), r.get("list_id",""), r.get("gameId",""), r.get("nhl_id",""), r.get("side",""), r.get("line",""), r.get("player",""))

def agrees(r):
    try:
        return int(float(r.get("agrees_n") or 0))
    except Exception:
        return 0

def pending_res(s):
    s = (s or "").strip()
    return s == "" or s.upper() == "PENDING"

graded_ok = grade_rc == 0 and os.path.exists("majority/graded_sides.csv")
after_g = load("majority/graded_sides.csv") if graded_ok else []
before_g = load(before["graded"])
bg = {gkey(r): r for r in before_g}

new_five = []
changed_five = []
if graded_ok:
    for r in after_g:
        prev = bg.get(gkey(r))
        if agrees(r) < 5:
            continue
        now_done = not pending_res(r.get("result"))
        if prev is None:
            if now_done:
                new_five.append(r)
        else:
            was_pending = pending_res(prev.get("result"))
            if was_pending and now_done:
                new_five.append(r)
            elif (not was_pending) and now_done and (
                prev.get("result") != r.get("result") or prev.get("actual") != r.get("actual") or prev.get("units") != r.get("units")
            ):
                changed_five.append((prev, r))

def pkey(r):
    return (r.get("game_date_et",""), r.get("espn_id",""), r.get("playerId",""), r.get("model",""), r.get("pick",""), r.get("line",""))

after_p = load("models_extra/saves_pregame/forward_picks.csv")
before_p = load(before["pre"])
bp = {pkey(r): r for r in before_p}
new_pre = []
for r in after_p:
    prev = bp.get(pkey(r))
    ar = (r.get("result") or "").strip()
    if pending_res(ar):
        continue
    if prev is None or pending_res(prev.get("result")):
        new_pre.append(r)

def skey(r):
    return (r.get("model",""), r.get("period",""), r.get("game_date",""), r.get("espn_id",""), str(r.get("playerId","")).replace(".0",""), r.get("pick",""), r.get("line",""))

after_s = load("models_extra/shadow/forward_picks.csv")
before_s = load(before["shadow"])
bs = {skey(r): r for r in before_s}
new_sh = []
for r in after_s:
    if r.get("model") not in ("saves", "saves_bc") or r.get("period") != "forward":
        continue
    ar = (r.get("pick_result") or "").strip()
    if pending_res(ar):
        continue
    prev = bs.get(skey(r))
    if prev is None or pending_res(prev.get("pick_result")):
        new_sh.append(r)

# team lookup
team_of = {}
try:
    import pandas as pd
    sk = pd.read_pickle("data/s2026.pkl" if os.path.exists("data/s2026.pkl") else "shadow/s2026_live.pkl")
    sk = sk.sort_values("gameDate")
    for rec in sk.itertuples():
        team_of[(str(int(rec.playerId)), str(rec.gameId))] = rec.teamAbbrev
        team_of[("p", str(int(rec.playerId)))] = rec.teamAbbrev
except Exception as e:
    notes.append(f"team lookup failed: {e}")

def team_for(r):
    t = team_of.get((str(r.get("nhl_id","")), str(r.get("gameId","")))) or team_of.get(("p", str(r.get("nhl_id",""))))
    return t or ""

def amer(p):
    try:
        v = float(p)
    except Exception:
        return str(p)
    n = int(round(v))
    return f"+{n}" if n > 0 else str(n)

def units_of(rs):
    u = 0.0
    n = 0
    for r in rs:
        if r.get("result") in ("W", "L") and r.get("units") not in ("", None):
            u += float(r["units"])
            n += 1
    return u, n

def implied(price):
    p = float(price)
    return (-p) / ((-p) + 100) if p < 0 else 100 / (p + 100)

def summ(rs):
    w = sum(1 for r in rs if r.get("result") == "W")
    l = sum(1 for r in rs if r.get("result") == "L")
    v = sum(1 for r in rs if r.get("result") not in ("W", "L") and not pending_res(r.get("result")))
    priced = [r for r in rs if r.get("result") in ("W", "L") and r.get("units") not in ("", None) and r.get("price") not in ("", None)]
    u = sum(float(r["units"]) for r in priced)
    be = 100 * sum(implied(r["price"]) for r in priced) / len(priced) if priced else None
    hit = 100 * w / (w + l) if (w + l) else None
    return w, l, v, u, hit, be, len(priced)

def inband(r):
    return str(r.get("in_band","")).lower() in ("true", "1", "yes")

def flag_text(r):
    raw = (r.get("flags") or "").strip()
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    shown = []
    for p in parts:
        if p.startswith("O25"):
            if "O25" not in shown:
                shown.append("O25")
        else:
            shown.append(p)
    clean = str(r.get("clean","")).lower() in ("true", "1", "yes")
    if not shown and clean:
        return "CLEAN"
    if clean and "GAME4" in shown and not any(x in shown for x in ("O25", "HOT", "MODEL_AHEAD")):
        return "GAME4 (CLEAN)"
    if clean and not shown:
        return "CLEAN"
    if not shown:
        return "none"
    return ", ".join(shown)

def book(r):
    src = (r.get("price_source") or "").lower()
    return "Fliff" if src == "fliff" else "DK"

def fmt_price(r):
    return amer(r.get("price"))

# shadow volume journal bits
sv_note = ""
if sv_rc == 0:
    lines = sv_out.splitlines()
    keep = [ln.strip() for ln in lines if ln.strip().startswith(("forward decided", "agrees", "disagrees")) or "Forward decided" in ln or "Cumulative decided" in ln]
    sv_note = " | ".join(keep)

should = bool(new_five or new_pre or new_sh) and graded_ok and grade_rc == 0

msg = ""
if should:
    out = []
    if not freeze_ok:
        out.append(f"FREEZE ALERT: verify_freeze.py did not print ok ({freeze_line}). Not re-locked.")
        out.append("")
    dates = sorted({r["date"] for r in new_five})
    label = ", ".join(f"{d[4:6].lstrip('0')}/{d[6:].lstrip('0')}" for d in dates) if dates else datetime.now().strftime("%b %-d")
    if new_five:
        out.append(f"NHL SOG majority-list grades for {label} (paper only; 5 or more of 7 tests). Not a FINAL CALL and not for the real card.")
        out.append("")
        tw, tl, tv, tu, th, tbe, tn = summ(new_five)
        books = Counter(book(r) for r in new_five)
        booknote = "all " + str(len(new_five)) + " at " + books.most_common(1)[0][0] if len(books) == 1 else ", ".join(f"{k} {v}" for k, v in books.items())
        out.append(f"Tonight's 5+-of-7 sides: {tw}-{tl}" + (f"-{tv} void" if tv else "") + f", {tu:+.2f}u at actual posted prices ({booknote}).")
        out.append("")
        by = defaultdict(list)
        order = []
        for r in new_five:
            g = r.get("game") or "unknown game"
            if g not in by:
                order.append(g)
            by[g].append(r)
        for g in order:
            rs = by[g]
            gw = sum(1 for r in rs if r["result"] == "W")
            gl = sum(1 for r in rs if r["result"] == "L")
            out.append(f"{g}: {gw}-{gl}")
            for r in rs:
                tm = team_for(r)
                who = f"{r['player']} ({tm})" if tm else r["player"]
                act = r.get("actual") or ""
                try:
                    act_s = str(int(float(act))) if act != "" else "?"
                except Exception:
                    act_s = act
                band = "inside band" if inband(r) else "outside band"
                res = r.get("result")
                sog = f"{act_s} SOG" if act != "" else "SOG n/a"
                out.append(f"- {who} {r['side']} {r['line']}: {agrees(r)}/7, {res} ({sog}) at {fmt_price(r)} {book(r)}, {band}. Flags: {flag_text(r)}")
            out.append("")
        five_all = [r for r in after_g if agrees(r) >= 5]
        w, l, v, u, hit, be, n = summ(five_all)
        out.append(f"Cumulative 5+-of-7: {w}-{l}-{v} void, {hit:.1f}% of {w+l} decided vs {be:.1f}% BE, {u:+.2f}u on {n} priced sides.")
        wi = [r for r in five_all if inband(r)]
        wo = [r for r in five_all if not inband(r)]
        w, l, v, u, hit, be, n = summ(wi)
        out.append(f"Inside the band (−150 or better): {w}-{l}-{v} void, {hit:.1f}% vs {be:.1f}% BE, {u:+.2f}u on {n}.")
        w, l, v, u, hit, be, n = summ(wo)
        out.append(f"Outside the band (worse than −150): {w}-{l}-{v} void, {hit:.1f}% vs {be:.1f}% BE, {u:+.2f}u on {n}.")
        ex = [r for r in after_g if agrees(r) == 5]
        w, l, v, u, hit, be, n = summ(ex)
        line = f"Exactly 5 of 7: {w}-{l}-{v} void, {hit:.1f}% of {w+l} vs {be:.1f}% BE, {u:+.2f}u."
        w, l, v, u, hit, be, n = summ([r for r in ex if inband(r)])
        line += f" Inside: {w}-{l}-{v} void, {hit:.1f}% vs {be:.1f}% BE, {u:+.2f}u on {n}."
        w, l, v, u, hit, be, n = summ([r for r in ex if not inband(r)])
        line += f" Outside: {w}-{l}-{v} void, {hit:.1f}% vs {be:.1f}% BE, {u:+.2f}u on {n}."
        out.append(line)
        out.append("")
        if changed_five:
            out.append("Earlier 5+-of-7 grades changed since the previous run:")
            for prev, r in changed_five:
                tm = team_for(r)
                who = f"{r['player']} ({tm})" if tm else r["player"]
                out.append(f"- {who} {r['side']} {r['line']}, {r.get('game','')}, {r['date']}, {agrees(r)}/7: result {prev.get('result')} -> {r.get('result')}, actual SOG {prev.get('actual')} -> {r.get('actual')}, units {prev.get('units')} -> {r.get('units')}.")
            out.append("")
        # flags block from forward report
        fp = "majority/flags_forward_report.md"
        if os.path.exists(fp):
            out.append("Flags (forward from Dec 7, paper):")
            want = {
                "5+ of 7 list, all": "5+ of 7 list, all",
                "flag O25 (OVER 2.5)": "O25",
                "flag HOT": "HOT",
                "flag MODEL_AHEAD": "MODEL_AHEAD",
                "flag GAME4": "GAME4",
                "flagged (any of O25/HOT/MODEL_AHEAD)": "Flagged (any of O25/HOT/MODEL_AHEAD)",
                "CLEAN list (none of the three)": "CLEAN",
            }
            section = False
            for ln in open(fp):
                if ln.startswith("## 5+ of 7"):
                    section = True
                    continue
                if ln.startswith("## ") and section:
                    break
                if not section or not ln.startswith("|"):
                    continue
                cells = [c.strip() for c in ln.strip().strip("|").split("|")]
                if cells and cells[0] in want:
                    # group, sides, graded, W-L, hit, units, BE, inband, inband units, pending, progress
                    wl = cells[3] if len(cells) > 3 else ""
                    units = cells[5] if len(cells) > 5 else ""
                    prog = cells[10] if len(cells) > 10 else ""
                    out.append(f"- {want[cells[0]]}: {wl}, {units}u ({prog})")
            out.append("Flags are display only and do not change the card, gates, or the 7-test vote.")
            out.append("")
    elif not freeze_ok:
        pass

    # challenger if newly graded
    def graded_count(path):
        if not os.path.exists(path):
            return None
        for ln in open(path):
            if "Graded player-lines:" in ln:
                try:
                    return int(ln.split(":")[-1].strip())
                except Exception:
                    return None
        return None
    prev_n = graded_count(before["cv4"])
    now_n = graded_count("challenger_v4/forward_summary.md")
    if prev_n is not None and now_n is not None and now_n > prev_n:
        rows = {}
        for ln in open("challenger_v4/forward_summary.md"):
            if ln.startswith("|"):
                cells = [c.strip() for c in ln.strip().strip("|").split("|")]
                if cells and cells[0] in ("champ", "v4", "RS", "RSP"):
                    rows[cells[0]] = cells
        out.append(f"Challenger v4 (paper, forward from Dec 7): {now_n - prev_n} newly graded forward player-lines ({now_n} graded total).")
        def nv(name):
            c = rows.get(name)
            if not c:
                return "n/a"
            # variant n logloss brier nv5_n nv5_W-L nv5_units
            return f"{c[5]}, {float(c[6]):+.2f}u"
        out.append(f"In-band: v4 {nv('v4')} vs champion {nv('champ')}.")
        out.append(f"Pairing layer, in-band: RS {nv('RS')} vs RSP {nv('RSP')}.")
        out.append("")

    if new_pre or new_sh:
        out.append("Total saves (paper)")
        out.append("")
        out.append("These are paper only. They are not on the real card and are not a FINAL CALL.")
        out.append("")
    if new_pre:
        out.append("Pregame-locked picks (the ones that count as real forward picks), newly graded tonight.")
        for r in sorted(new_pre, key=lambda x: (x.get("game_date_et",""), x.get("game",""), x.get("player",""), x.get("model",""))):
            side = (r.get("pick") or "").upper()
            res = r.get("result") or ""
            res_show = {"win":"W","loss":"L","push":"P","VOID_dnp":"VOID_dnp"}.get(res, res)
            act = r.get("actual_saves") or ""
            act_bit = ""
            if act != "" and res != "VOID_dnp":
                try:
                    act_bit = f" ({int(float(act))} saves)"
                except Exception:
                    act_bit = f" ({act} saves)"
            starter = r.get("starter_status") or ""
            out.append(f"- {r['player']} ({r.get('team','')}) {side} {r['line']} in {r.get('game','')}, {r.get('game_date_et','')}: {res_show}{act_bit} at {amer(r.get('pick_price'))} DK, model {r.get('model')}, starter {starter}")
        out.append("")
        last = open("models_extra/shadow/last_run.txt").read().strip() if os.path.exists("models_extra/shadow/last_run.txt") else ""
        out.append("Cumulative pregame, in-band only (−150 or better), from last_run.txt:")
        pre_part = [p for p in last.split(" | ") if p.strip().startswith("saves pregame")]
        out.append(pre_part[0] if pre_part else "pregame summary unavailable")
        out.append("saves_bc is the same model plus a bias correction for its average miss so far this season.")
        out.append("")
    if new_sh:
        out.append("Post-start shadow ledger (scored after games started; kept for comparison with the pregame record), newly graded tonight.")
        # team from pregame or goalie
        gteam = {}
        try:
            import pandas as pd
            gg = pd.read_pickle("models_extra/data/forward/goalie_all.pkl")
            for rec in gg.itertuples():
                gteam[str(int(rec.playerId))] = rec.teamAbbrev
        except Exception:
            pass
        pre_team = {}
        for r in after_p:
            pre_team[str(r.get("playerId","")).replace(".0","")] = r.get("team","")
        for r in sorted(new_sh, key=lambda x: (x.get("game_date",""), x.get("game",""), x.get("player",""), x.get("model",""))):
            pid = str(r.get("playerId","")).replace(".0","")
            tm = pre_team.get(pid) or gteam.get(pid) or ""
            who = f"{r['player']} ({tm})" if tm else r["player"]
            side = (r.get("pick") or "").upper()
            res = r.get("pick_result") or ""
            res_show = {"win":"W","loss":"L","push":"P"}.get(res, res)
            out.append(f"- {who} {side} {r['line']} in {r.get('game','')}, {r.get('game_date','')}: {res_show} at {amer(r.get('pick_price'))}, model {r.get('model')}")
        last = open("models_extra/shadow/last_run.txt").read().strip() if os.path.exists("models_extra/shadow/last_run.txt") else ""
        out.append("")
        out.append("Cumulative shadow in-band (from last_run.txt):")
        for p in last.split(" | "):
            ps = p.strip()
            if ps.startswith("saves forward") or ps.startswith("saves_bc forward"):
                out.append("- " + ps)
        out.append("")
    msg = "\n".join(out).strip() + "\n"
    open(f"majority/room_{DAY}.txt", "w").write(msg)

# journal
j = []
j.append(f"NHL SOG nightly majority-list grader, {datetime.now().strftime('%Y-%m-%d %I:%M %p')} PT run.")
j.append("")
j.append(f"grade_majority.py exit {grade_rc}. New 5+-of-7 graded sides: {len(new_five)}. Earlier 5+-of-7 grade changes: {len(changed_five)}.")
if "Skipped dates" in grade_out:
    for ln in grade_out.splitlines():
        if ln.startswith("Skipped dates"):
            j.append(ln)
if "HTTP 400" in grade_out or "stats API failed" in grade_out:
    j.append("NHL stats API warnings were present; see grade_run log.")
j.append(f"Pregame saves newly graded: {len(new_pre)}. Shadow saves newly graded: {len(new_sh)}.")
pend_pre = sum(1 for r in after_p if pending_res(r.get("result")))
j.append(f"Pregame saves still pending: {pend_pre}.")
j.append(f"shadow_volume.py exit {sv_rc}. {sv_note}")
j.append("Shadow volume is logged only; not for the room.")
j.append(f"flags_report.py exit {flags_rc}.")
j.append(f"verify_freeze.py: {freeze_line}")
def _gc(path):
    if not os.path.exists(path):
        return None
    for ln in open(path):
        if "Graded player-lines:" in ln:
            try:
                return int(ln.split(":")[-1].strip())
            except Exception:
                return None
    return None
j.append(cv_note + f"; graded player-lines {_gc(before['cv4'])} -> {_gc('challenger_v4/forward_summary.md')}.")
if notes:
    j.append("Notes: " + "; ".join(notes))
j.append("Room message written." if should else "Nothing newly graded that qualifies for the room. No room message.")
open(os.path.join(CUR, f"journal_{DAY}.txt"), "w").write("\n".join(j) + "\n")

if should and msg:
    print("POST_TO_BETTING_APP_ROOM 2e2f57d4-4f25-4f8a-a685-d5219cb0a9e4")
    print(msg)
