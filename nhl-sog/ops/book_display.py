#!/usr/bin/env python3
"""Reversible book pause and display copies. The frozen NHL builder and its internal outputs stay unchanged.

  python3 ops/book_display.py build <same arguments as build_sheet.py>
  python3 ops/book_display.py render <sheet.xlsx> [--post <post.txt>] [--out <display.xlsx>]
  python3 ops/book_display.py clean [file]          # prints cleaned text; reads stdin if no file
  python3 ops/book_display.py status
  python3 ops/book_display.py enable | disable
"""
import argparse, csv, json, os, re, shutil, subprocess, sys, tempfile
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONFIG = os.path.join(HERE, "book_settings.json")
PT = ZoneInfo("America/Los_Angeles")

def config():
    with open(CONFIG) as f:
        return json.load(f)

def paused():
    return not bool(config()["fliff_enabled"])

def list_paused(list_id):
    """True if this NHL list was created during a pause. Historical lists keep their original grading."""
    m = re.match(r"^(\d{8})_(\d{4})", str(list_id))
    if not m:
        return False
    t = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M").replace(tzinfo=PT)
    for p in config().get("pauses", []):
        start = datetime.fromisoformat(p["start"]).replace(second=0, microsecond=0)
        end = datetime.fromisoformat(p["end"]) if p.get("end") else None
        if t >= start and (end is None or t < end):
            return True
    return False

def fmt(v):
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return "n/a"
    return f"{n:+d}"

def is_fliff(v):
    return str(v or "").strip().lower() == "fliff"

def filter_events(events):
    """Return copies of event data without Fliff, leaving saved raw files untouched."""
    if not paused():
        return events
    out = []
    for e in events:
        if isinstance(e, dict) and isinstance(e.get("bookmakers"), list):
            e = dict(e)
            e["bookmakers"] = [b for b in e["bookmakers"] if not is_fliff(b.get("key"))]
        out.append(e)
    return out

# 2026-12-28 (user-requested, display only): no shop-at prices on any book.
# Independent of the Fliff pause. Frozen model files and internal tracking copies stay unchanged.
_SHOP = r"shop[-_ ]?at"
_PRICE = r"(?:[+\-\u2212]\d+|\d+(?:\.\d+)?x|n/a|none|unknown|unavailable)"
_BOOK = r"(?:DraftKings|DK|Novig|Fliff)"
_BETTER = r"(?:\s+or\s+better)?(?:\s+(?:for|on)\s+" + _BOOK + r"(?:(?:/|\s+and\s+|\s*,\s*)" + _BOOK + r")*)?"
_FRAG = r"(?:\*{1,2})?" + _SHOP + r"(?:\s+prices?)?(?:\*{1,2})?\s*[:=]?\s*(?:" + _BOOK + r"\s+)?" + _PRICE + _BETTER + r"(?:\*{1,2})?"

def _strip_shop_line(line):
    if not re.search(_SHOP + r"|\bFliff at [+\-\u2212]?\d+ or better", line, re.I):
        return line
    s = line
    tick = chr(96)
    path = re.escape(tick) + r"?(?:[^\s,]+/)?" + r"\d{8}(?:_\d{4})?_shop_at\.txt" + re.escape(tick) + "?"
    s = re.sub(r",\s*" + path, "", s, flags=re.I)
    s = re.sub(path + r"\s*,\s*", "", s, flags=re.I)

    # Replace "shop-at -115 (DK -135)" with the DraftKings price.
    s = re.sub(_FRAG + r"\s*\(\s*((?:DK|DraftKings)\s*[+\-\u2212]?\d+)([^()]*)\)",
               lambda m: m.group(1) + m.group(2), s, flags=re.I)

    # Separate instructions to skip a price worse than the shop-at price.
    sentences = re.split(r"(?<=[.!?])\s+", s)
    kept = []
    for sentence in sentences:
        plain = sentence.strip().lstrip("*-• ").strip()
        if re.search(_SHOP, plain, re.I) and re.match(r"(?i)(?:please\s+)?skip\s+(?:any|if|the\s+(?:bet|pick)|a\s+(?:bet|pick)|bets?|picks?)\b", plain):
            if not re.search(r"\b(?:OVER|UNDER)\b", plain):
                continue
        kept.append(sentence)
    s = " ".join(kept) if len(kept) != len(sentences) else s
    s = re.sub(r"(?i)\s*[,;]?\s*skip\s+if\s+(?:the\s+)?(?:app|offered|current)?\s*price\s+(?:is\s+)?worse\s+than\s+(?:the\s+)?shop[-_ ]?at(?:\s+price)?", "", s)
    s = re.sub(r"(?i)\s+and\s+confirm\s+the\s+app\s+price\s+is\s+still\s+at\s+or\s+better\s+than\s+the\s+shop[-_ ]?at\s+price", "", s)
    s = re.sub(r"\s*\((?:worse|better|beats|equal)(?:\s+than)?\s+(?:the\s+)?" + _SHOP + r"[^()]*\)", "", s, flags=re.I)

    cmp = r"(?:(?:is\s+)?(?:worse|better)\s+than|beats)\s+(?:the\s+)?"
    s = re.sub(r"\s*[,;|]\s*(?:" + cmp + r")?" + _FRAG, "", s, flags=re.I)
    s = re.sub(r"\s*\(\s*" + _FRAG + r"\s*\)", "", s, flags=re.I)
    s = re.sub(r"\(\s*" + _FRAG + r"\s*[,;]\s*", "(", s, flags=re.I)
    s = re.sub(r"(^|(?<=[.!?]\s))" + _FRAG + r"(?:\s*\(\s*((?:DK|DraftKings)(?:\s+now)?\s*[+\-\u2212]?\d+)\s*\))?\s*\.?\s*",
               lambda m: m.group(1) + (m.group(2) + ". " if m.group(2) else ""), s, flags=re.I)
    s = re.sub(r"\s*[,;]\s*(?:" + cmp + r")?shop[-_ ]?at(?:\s+price)?(?=$|[.;,)\]])", "", s, flags=re.I)
    s = re.sub(r",\s*Fliff at [+\-\u2212]?\d+ or better", "", s, flags=re.I)

    if re.search(_SHOP, s, re.I):
        prefix_m = re.match(r"^(\s*(?:[-*\u2022]|\d+[.)])\s+)", s)
        prefix = prefix_m.group(1) if prefix_m else ""
        sentences = re.split(r"(?<=[.!?])\s+", s[len(prefix):])
        kept_sentences = []
        for sentence in sentences:
            if not re.search(_SHOP, sentence, re.I):
                kept_sentences.append(sentence)
                continue
            parts = re.split(r"(\s*[;,]\s*)", sentence)
            kept = []
            for k in range(0, len(parts), 2):
                clause = parts[k]
                if not re.search(_SHOP, clause, re.I):
                    if kept:
                        kept.append(parts[k - 1])
                    kept.append(clause)
            joined = "".join(kept).strip()
            if joined.strip(" .*:-"):
                if sentence.endswith(".") and not joined.endswith((".", "!", "?")):
                    joined += "."
                kept_sentences.append(joined)
        if not kept_sentences:
            return ""
        s = prefix + " ".join(kept_sentences)
    s = re.sub(r"\(\s*\)", "", s)
    s = re.sub(r"(?<=\S)[ \t]{2,}", " ", s)
    s = re.sub(r"\s+([.;,])(?=\s|$)", r"\1", s)
    return s.rstrip()

def strip_shop_at(text):
    if text is None:
        return None
    if not re.search(_SHOP + r"|\bFliff at [+\-\u2212]?\d+ or better", text, re.I):
        return text
    lines = text.splitlines()
    out = []
    i = 0
    item = re.compile(r"^\s*(?:[-*\u2022]|\d+[.)])\s")
    empty = re.compile(r"^\s*No DraftKings bets or 5 of 7 sides", re.I)
    while i < len(lines):
        line = lines[i]
        plain = line.strip().lstrip("#*_-\u2022 \t").strip()
        heading = bool(re.match(r"^shop[-_ ]?at\s+prices?\b", plain, re.I) or
                       re.match(r"^shop[-_ ]?at\s+price\s*(?:\(|:)", plain, re.I) or
                       re.match(r"^shop[-_ ]?at\s*[:*]?\s*$", plain, re.I))
        if heading:
            i += 1
            j = i
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and (item.match(lines[j]) or empty.match(lines[j])):
                i = j
                while i < len(lines) and (item.match(lines[i]) or empty.match(lines[i])):
                    i += 1
            while out and not out[-1].strip() and i < len(lines) and not lines[i].strip():
                i += 1
            continue
        cleaned = _strip_shop_line(line)
        if line.strip() and not cleaned.strip():
            i += 1
            continue
        out.append(cleaned)
        i += 1
    while len(out) > 1 and not out[-1].strip() and not out[-2].strip():
        out.pop()
    result = re.sub(r"\n{3,}", "\n\n", "\n".join(out))
    if text.endswith("\n"):
        result += "\n"
    return result

def clean_line(line):
    s = line
    s = re.sub(r",\s*Fliff at ([+\-\u2212]?\d+) or better", "", s, flags=re.I)
    s = re.sub(r",\s*Fliff not checked, so (DK [+\-\u2212]?\d+) decides the band", r", so \1 decides the band", s, flags=re.I)
    s = re.sub(r",\s*Fliff not checked", "", s, flags=re.I)
    s = re.sub(r",\s*Fliff checked:\s*(?:not offered on Fliff(?:\s*\([^)]*\))?|not captured(?:\s*\([^)]*\))?|different line|[^,;]*)", "", s, flags=re.I)
    s = re.sub(r",\s*Fliff [+\-\u2212]?\d+", "", s, flags=re.I)
    s = re.sub(r"\s*\[Fliff check\]", "", s, flags=re.I)
    s = re.sub(r"sheet status Fliff check", "not on the DraftKings list", s, flags=re.I)
    s = re.sub(r",\s*\d+\s+Fliff checks?\b", "", s, flags=re.I)
    s = re.sub(r"\bDK/Fliff\b", "DK", s, flags=re.I)
    s = re.sub(r"\bDraftKings/Fliff\b", "DraftKings", s, flags=re.I)
    s = re.sub(r"\bDraftKings,\s*Fliff\b", "DraftKings", s, flags=re.I)
    s = re.sub(r"\(\s*(\d+)\s+DK,\s*\d+\s+Fliff\s*\)", r"(\1 DK)", s, flags=re.I)
    s = re.sub(r"(?<=[.;]\s)(?:Fliff\b[^.;]*|not offered on Fliff[^.;]*)[.;]\s*", "", s, flags=re.I)
    s = re.sub(r"Fliff no-vig (\d+(?:\.\d+)?%) vs DK no-vig", r"book agreement: \1 vs DK no-vig", s, flags=re.I)
    s = re.sub(r"Fliff line ([\d.]+) vs DK", r"book agreement: line \1 vs DK", s, flags=re.I)
    s = re.sub(r"Not on the card:\s*Fliff check\b[^.]*\.?", "Not on the card: not a DraftKings bet.", s, flags=re.I)
    s = re.sub(r"(?<![\w/])(?:/workspace/nhl-sog/)?sheets/(?=\d{8}_[^/\s]*_picks\.xlsx)", lambda m: m.group(0) + "display/", s)
    return _strip_shop_line(s)

# 2026-12-28 (user-requested): the -150 price band no longer separates displayed sides.
# Applies only to newly cleaned display text; paper-tracker records keep their own definitions.
_PB = r"(?:(?:both|all|still)[ ]+)?(?:in[ -]band|inside[ ]+(?:the[ ]+)?(?:price[ ]+)?band|outside[ ]+(?:the[ ]+)?(?:price[ ]+)?band|outside-band|out[ ]+of[ ]+(?:the[ ]+)?(?:price[ ]+)?band)(?:[ ]*\((?:worse[ ]+than[ ]+)?[-\u2212]150\))?"
_PB_PLAYER = re.compile(r"(?:\[O1\.5 HIGHLIGHT\]\s*)?(?:[A-ZÀ-ÖØ-Þ][\w'’.\-]*\s+){0,5}[A-ZÀ-ÖØ-Þ][\w'’.\-]*\s+\([^()]+\)\s*,?\s+(?:OVER|UNDER)\s+\d")

def remove_price_band_display(text):
    if text is None or not re.search(r"band|150 or better", text, re.I):
        return text
    out = []
    for line in text.splitlines(keepends=True):
        nl = "\n" if line.endswith("\n") else ""
        s = line[:-1] if nl else line
        # Preserve separate paper-experiment descriptions and records.
        if re.search(r"logged, not counted|forward in-band|in-band graded|puck line|saves pregame|edge8|model-led shadow", s, re.I):
            s2 = re.sub(r"\s*\((?:DK\s*)?[-\u2212]150 or better\)|\s*,?\s*\bin[ -]band\b|\s*\(?\bprice band\b\)?", "", s, flags=re.I)
            out.append(s2 + nl)
            continue
        if re.fullmatch(r"\s*(?:[-*•]\s*)?(?:\*\*)?(?:(?:inside|in)[ -](?:the )?(?:price )?band)(?:\*\*)?\s*:?\s*(?:\*\*)?\s*", s, re.I):
            continue
        m = re.match(r"^\s*(?:[-*•]\s*)?(?:\*\*)?(?:outside (?:the )?(?:price )?band|out of band)(?:\*\*)?(?:\s*\([^)]*\))?(?:,\s*(?:skip|logged only))?\s*:\s*(?:\*\*)?\s*(.*)$", s, re.I)
        if m:
            body = m.group(1).strip()
            if not body or re.fullmatch(r"(?:none|n/a)[.]?", body, re.I):
                continue
            parts, end = [], 0
            for sep in re.finditer(r";\s+", body):
                rest = body[sep.end():]
                if _PB_PLAYER.match(rest) or re.match(r"\[[O]", rest) or re.match(r"[A-Z][^;,]{1,50}\s+(?:OVER|UNDER)\s+\d", rest):
                    parts.append(body[end:sep.start()])
                    end = sep.end()
            parts.append(body[end:])
            for j, part in enumerate(parts):
                out.append("- " + remove_price_band_display(part.strip()) + (nl if j == len(parts)-1 else "\n"))
            continue
        s = re.sub(r"\s*\(\d+\s+in[ -]band,\s*(?:and\s+)?\d+\s+outside(?:\s+the)?(?:\s+price)?\s+band\)", "", s, flags=re.I)
        s = re.sub(r"(Count check:\s*\d+\s+(?:sheet\s+)?rows?.*?)\s*=\s*\d+\s+in[ -]band\s*\+\s*\d+\s+outside(?:\s+the)?(?:\s+price)?\s+band", r"\1", s, flags=re.I)
        s = re.sub(r"^\s*\d+\s+sides:\s*\d+\s+in band,\s*\d+\s+outside (?:the )?(?:price )?band", lambda m: m.group(0).split(":")[0], s, flags=re.I)
        s = re.sub(r",\s*(?:so\s+)?DK\s*[+\-\u2212]?\d+\s+decides the band(?:\s+and\s+is\s+(?:not\s+)?worse\s+than\s+[-\u2212]150)?", "", s, flags=re.I)
        s = re.sub(r"(5\+\s+of\s+7\s+sides),\s*DK\s*[-\u2212]150\s+or better", r"\1, all prices", s, flags=re.I)
        if s.strip() == "No 5+ sides in band on this pass.":
            out.append(line.replace("No 5+ sides in band on this pass.", "No 5+ of 7 sides listed above."))
            continue
        if not re.match(r"\s*Correlation:", s, re.I) or re.search(r"sides in band,", s, re.I):
            s = re.sub(r",\s*" + _PB + r"(?=\s*(?:[.;,)]|$))", "", s, flags=re.I)
            if s.startswith("Correlation:"):
                s = re.sub(r"(?<=sides) in[ -]band(?=,)", "", s, flags=re.I)
        s = re.sub(r"\s*,?\s*\b(?:in|inside|outside)[ -](?:the )?(?:price )?band\b|\s*\(?\bprice band\b\)?", "", s, flags=re.I)
        out.append(s + nl)
    return "".join(out)

# 2026-12-29 (user: "Drop the dk no vig test" / "Yes turn it on"): the DraftKings blended-EV list is no longer a gate.
# The official card comes from picks/<list_id>_card.txt (ops/select_card.py). Display only: removes the old
# "Not listed" / "not on the DraftKings list" / "no positive blended EV at DraftKings" wording and shows the real reason;
# sides on the card show "On the card". Never edits picks/<list_id>_post.txt or the sheets by itself.
_CARD_CACHE = {}

def _card_sides(list_id):
    """{(player, SIDE, line)} on the card, or None if no card file."""
    if not list_id:
        return None
    if list_id in _CARD_CACHE:
        return _CARD_CACHE[list_id]
    p = os.path.join(ROOT, "picks", f"{list_id}_card.txt")
    res = None
    if os.path.exists(p):
        res = set()
        for ln in open(p):
            m = re.match(r"^- (.+?) \([^)]*\), (.+?), (?:\d{1,2}:\d\d [AP]M PT|start time n/a|[^,]+), (OVER|UNDER) ([\d.]+), agrees (\d+) of 7", ln.strip())
            if m:
                res.add((m.group(1).strip(), m.group(3), float(m.group(4))))
    if res is not None and _card_is_error(p):
        res = None
    _CARD_CACHE[list_id] = res
    return res

def _card_is_error(p):
    try:
        with open(p) as f:
            return f.read().lstrip().upper().startswith("ERROR")
    except Exception:
        return False

def _list_id_from_name(path):
    if not path:
        return None
    b = os.path.basename(str(path))
    m = re.match(r"(?:finalcall_draft_)?(\d{8})(?:_D)?_(\d{4})", b)
    if m:
        return f"{m.group(1)}_{m.group(2)}"
    return None

def _side_on_line(line):
    m = re.search(r"\b(OVER|UNDER)\s+([\d.]+)", line)
    pm = re.search(r"^(?:[-*•]\s*)?(?:\[[^\]]*\]\s*)?([^,()\[\]]+?)\s+\(", line.strip())
    if not pm:
        pm = re.search(r"^(?:[-*•]\s*)?(?:\[[^\]]*\]\s*)?(.+?)\s+(?:OVER|UNDER)\s+[\d.]+", line.strip())
    if not m or not pm:
        return None
    return (pm.group(1).strip(), m.group(1), float(m.group(2)))

def _agrees_on_line(line):
    m = re.search(r"\b(\d) of 7\b", line)
    return int(m.group(1)) if m else None

def drop_dk_list_wording(text, list_id=None):
    if not text or not re.search(r"not listed|draftkings list|draftkings-listable|positive blended EV at DraftKings|not a DraftKings bet", text, re.I):
        return text
    card = _card_sides(list_id)
    out = []
    for line in text.splitlines(keepends=True):
        s = line
        side = _side_on_line(s)
        on_card = card is not None and side is not None and side in card
        n = _agrees_on_line(s)
        # summary counts
        s = re.sub(r"(\d+) Not listed, \d+ DraftKings-listable", r"\1 cleared the other gates", s)
        if card:
            s = re.sub(r"^(\s*)DraftKings list: none\.\s*Official card: none\.", lambda m: m.group(1) + f"Official card: {len(card)} side{"s" if len(card) != 1 else ""} (picks/{list_id}_card.txt).", s)
        else:
            s = re.sub(r"^(\s*)DraftKings list: none\.\s*Official card: none\.", r"\1Official card: none.", s)
        s = re.sub(r"^(\s*)DraftKings list:\s*", r"\1Official card: ", s)
        s = re.sub(r"^(\s*)Not listed: (\d+) sides?, none on the official card\.",
                   lambda m: f"{m.group(1)}Cleared every other gate: {m.group(2)} side{'s' if m.group(2) != '1' else ''} (see each line for the card or the reason).", s)
        # per-side reasons
        if on_card:
            s = re.sub(r"Not listed:\s*", "On the card: ", s)
            s = re.sub(r"not on card: not on the DraftKings list\s*\(([^)]*)\)", r"On the card (\1)", s, flags=re.I)
            s = re.sub(r"Not on the card: not on the DraftKings list\s*\(([^)]*)\)", r"On the card (\1)", s, flags=re.I)
            s = re.sub(r"not on card: not on the DraftKings list", "On the card", s, flags=re.I)
            s = re.sub(r"Not on the card: not on the DraftKings list", "On the card", s, flags=re.I)
        else:
            if n is not None and n < 5:
                why = f"only {n} of 7 agree (need 5)"
            elif card is None:
                why = "see picks/<list_id>_card.txt for the official card"
            else:
                why = "not on the official card"
            s = re.sub(r"Not listed:\s*", f"cleared the other gates, but {why}: ", s)
            s = re.sub(r"not on card: not on the DraftKings list", f"not on card: {why}", s, flags=re.I)
            s = re.sub(r"Not on the card: not on the DraftKings list", f"Not on the card: {why}", s, flags=re.I)
        s = re.sub(r";\s*no positive blended EV at DraftKings", "", s, flags=re.I)
        s = re.sub(r"no positive blended EV at DraftKings;?\s*", "", s, flags=re.I)
        s = re.sub(r";\s*positive blended EV at DraftKings but ([^;\n]*?), not listed", r"; \1", s, flags=re.I)
        s = re.sub(r"not on the DraftKings list", "cleared the other gates", s, flags=re.I)
        s = re.sub(r"\bNot listed\b", "cleared the other gates", s)
        s = re.sub(r"not a DraftKings bet", "cleared the other gates", s, flags=re.I)
        out.append(s)
    return "".join(out)


def clean_text(text, list_id=None):
    if text is None:
        return text
    return drop_dk_list_wording(remove_price_band_display(strip_shop_at(_clean_books_text(strip_shop_at(text)))), list_id)

def _clean_books_text(text):
    lines = text.splitlines()
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        st = line.strip()
        plain = st.lstrip("*#- ").strip()
        if re.match(r"^(?:\*\*)?Fliff[ -]check", plain, re.I):
            entry = bool(re.match(r"^Fliff check:\s*.+\s+(?:OVER|UNDER)\s+[\d.]+\s*\(", plain, re.I))
            i += 1
            while i < len(lines):
                nxt = lines[i]
                ns = nxt.strip()
                if not ns:
                    break
                if nxt[:1].isspace() or (not entry and re.match(r"^[-*\u2022]\s", ns)):
                    i += 1
                    continue
                break
            continue
        if re.match(r"^(?:\*\*)?Fliff (?:credits|prices|shop list|second pull)\b", plain, re.I):
            i += 1
            continue
        s = clean_line(line)
        if re.search("fliff", s, re.I):
            if re.match(r"^(?:[-*\u2022]|\d+[.)])\s", st) and re.search(r"\bfliff\s+[+\-\u2212]?\d+,\s*no DK price", s, re.I):
                i += 1
                continue
            parts = re.split(r"(?<=[.!?])\s+(?=[A-Z*])", s)
            kept = [p for p in parts if not re.search("fliff", p, re.I)]
            if kept and "".join(kept).strip(" -*\u2022"):
                s = " ".join(kept)
            else:
                clauses = s.split(";")
                kept2 = [c for c in clauses if not re.search("fliff", c, re.I)]
                if len(clauses) > 1 and kept2 and re.match(r"^(?:[-*\u2022]|\d+[.)])\s", kept2[0].strip()):
                    s = ";".join(kept2)
                else:
                    i += 1
                    continue
        out.append(s)
        i += 1
    result = re.sub(r"\n{3,}", "\n\n", "\n".join(out))
    if text.endswith("\n") or not result:
        result += "\n"
    return result

def clean_post(text, list_id=None):
    out = []
    skip = False
    for line in text.splitlines():
        if line and not line[0].isspace():
            skip = bool(re.match(r"^Fliff check:", line, re.I))
        if not skip:
            out.append(line)
    return clean_text("\n".join(out) + "\n")

def add_post_market(text, post, data_path=None):
    """2026-12-30 3:00 PM PT: display-only market probability for newly generated internal posts.
    The archived original post remains unchanged for paper tracking."""
    b = os.path.basename(str(post))
    m = re.fullmatch(r"(\d{8})(?:_(\d{4}))?_post\.txt", b)
    if not text or not text.strip() or not (m or data_path):
        return text
    if not data_path:
        name = f"{m.group(1)}_D_{m.group(2)}.csv" if m.group(2) else f"{m.group(1)}_D.csv"
        data_path = os.path.join(ROOT, "picks", name)
    from decimal import Decimal, ROUND_HALF_UP
    try:
        with open(data_path, newline="") as f:
            rows = list(csv.DictReader(f))
    except Exception as e:
        print(f"book_display: WARN market probabilities unavailable ({type(e).__name__})", file=sys.stderr)
        rows = []
    out = []
    for raw in text.splitlines(keepends=True):
        line = raw.rstrip("\r\n")
        ending = raw[len(line):]
        if line and not line[0].isspace() and ": " in line:
            edge = re.search(r"model [+\-\u2212]?\d+(?:\.\d+)? pts vs no-vig", line)
            if edge and not line[edge.end():].startswith(", market "):
                head = line.split(": ", 1)[1]
                hits = []
                for r in rows:
                    player = r.get("player", "")
                    for side in ("OVER", "UNDER"):
                        mm = re.match(re.escape(player + " " + side + " ") + r"([\d.]+)(?=\s|,|\()", head)
                        if player and mm:
                            try:
                                if abs(float(mm.group(1)) - float(r["line"])) < 1e-9:
                                    nv = Decimal(r["nv_over"])
                                    if not nv.is_finite() or not 0 <= nv <= 1:
                                        raise ValueError("invalid probability")
                                    hits.append(nv if side == "OVER" else 1 - nv)
                            except Exception:
                                hits.append(None)
                vals = set(hits)
                if len(vals) == 1 and None not in vals:
                    n = int((hits[0] * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
                    market = f", market {n}%"
                else:
                    market = ", market n/a"
                    print("book_display: WARN market probability missing or ambiguous for a post line", file=sys.stderr)
                line = line[:edge.end()] + market + line[edge.end():]
        out.append(line + ending)
    return "".join(out)


def atomic_text(path, text):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=d)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)

def display_path(sheet):
    return os.path.join(os.path.dirname(os.path.abspath(sheet)), "display", os.path.basename(sheet))

def archive_path(post):
    return os.path.join(os.path.dirname(os.path.abspath(post)), "internal_model_posts", os.path.basename(post))

def tracking_post(post):
    """Original frozen-builder post for paper tracking, if this post was cleaned."""
    a = archive_path(post)
    return a if os.path.exists(a) else post


def sheet_rows(sheet):
    import openpyxl
    wb = openpyxl.load_workbook(sheet, read_only=True, data_only=True)
    try:
        rows = list(wb["Picks"].iter_rows(values_only=True))
    finally:
        wb.close()
    if not rows:
        return []
    return [dict(zip(rows[0], r)) for r in rows[1:] if any(v is not None for v in r)]

def make_display_sheet(sheet, out=None):
    import openpyxl
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import PatternFill
    from openpyxl.utils import get_column_letter

    out = out or display_path(sheet)
    if os.path.abspath(out) == os.path.abspath(sheet):
        raise ValueError("display workbook must be separate from the internal workbook")
    wb = openpyxl.load_workbook(sheet)
    ws = wb["Picks"]
    cols = [c.value for c in ws[1]]
    widths = {c: ws.column_dimensions[get_column_letter(i)].width for i, c in enumerate(cols, 1)}
    hidden = ("offered_fliff", "fliff_shop_at", "shop_at", "offered_dk", "offered_prizepicks")
    for idx in range(len(cols), 0, -1):
        if cols[idx - 1] in hidden:
            ws.delete_cols(idx, 1)
    cols = [c.value for c in ws[1]]
    for i, c in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = widths.get(c, 14)
    card = _card_sides(_list_id_from_name(sheet))
    ci = {c: i for i, c in enumerate(cols)}
    for row in ws.iter_rows(min_row=2):
        st = row[ci["status"]].value if "status" in ci else None
        if st in ("Fliff check", "Not listed", "DK bet") or (
                st == "Skipped" and "status_reason" in ci and str(row[ci["status_reason"]].value or "").startswith("passes all checks but outside top")):
            key = None
            try:
                key = (str(row[ci["player"]].value).strip(), str(row[ci["side"]].value).upper(), float(row[ci["line"]].value))
            except Exception:
                key = None
            try:
                n_ag = int(row[ci["agrees_n"]].value)
            except Exception:
                n_ag = None
            if card is not None and key in card:
                row[ci["status"]].value = "On the card"
            elif st != "Skipped":
                row[ci["status"]].value = "Cleared other gates"
                if "status_reason" in ci and n_ag is not None and n_ag < 5:
                    rr = str(row[ci["status_reason"]].value or "")
                    row[ci["status_reason"]].value = (rr + "; " if rr else "") + f"not on card: only {n_ag} of 7 agree (need 5)"
        for cell in row:
            v = cell.value
            if isinstance(v, str):
                if re.search("fliff", v, re.I):
                    v2 = v.replace("Fliff check", "Cleared other gates")
                    v2 = re.sub(r"book agreement n/a \((?:no Fliff pull before the pass|bad Fliff price)\)", "book agreement n/a", v2, flags=re.I)
                    v = clean_line(v2)
                cell.value = _strip_shop_line(v)
    ws.conditional_formatting = type(ws.conditional_formatting)()
    if "Key" in wb.sheetnames:
        k = wb["Key"]
        for r in range(k.max_row, 1, -1):
            name = k.cell(r, 1).value
            if name in hidden or name == "(formatting note)":
                k.delete_rows(r, 1)
            elif name == "status":
                k.cell(r, 2).value = "'On the card' = official card: 5+ of 7, model edge at least 5 pts over DK no-vig, and every other gate passed (picks/<list_id>_card.txt). 'Cleared other gates' = passed the other gates but is under 5 of 7. 'Skipped' = did not pass the existing gates."
            else:
                for c in (1, 2):
                    v = k.cell(r, c).value
                    if isinstance(v, str):
                        k.cell(r, c).value = _strip_shop_line(v)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    wb.save(out)
    return out

def render(sheet, post=None, out=None, gate=None, archive=False):
    disp = make_display_sheet(sheet, out)
    if post:
        with open(post) as f:
            original = f.read()
        if archive:
            a = archive_path(post)
            os.makedirs(os.path.dirname(a), exist_ok=True)
            shutil.copy2(post, a)
            atomic_text(post, add_post_market(clean_post(original, _list_id_from_name(post)), post))
    return disp

def build(argv):
    script = os.path.join(ROOT, "build_sheet.py")
    if not paused():
        return subprocess.call([sys.executable, script] + argv)
    ap = argparse.ArgumentParser()
    ap.add_argument("picks"); ap.add_argument("gate"); ap.add_argument("out")
    ap.add_argument("--puck-drop", default=""); ap.add_argument("--date", default=None); ap.add_argument("--post", default=None)
    a = ap.parse_args(argv)
    p = subprocess.run([sys.executable, script] + argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode != 0:
        sys.stdout.write(p.stdout)
        return p.returncode
    disp = render(a.out, a.post, gate=a.gate, archive=bool(a.post))
    rows = sheet_rows(a.out)
    dk = [r for r in rows if r.get("status") == "DK bet"]
    for r in dk:
        print(f"DK bet: {r.get('player')} {r.get('side')} {float(r.get('line')):g}, {r.get('game')} "
              f"(DK {fmt(r.get('dk_price'))})")
    print(f"DraftKings bets: {len(dk)}; other sides: {len(rows) - len(dk)}; total sides: {len(rows)}")
    for line in p.stdout.splitlines():
        if re.search(r"skipped:|warning|error", line, re.I) and not re.search("fliff", line, re.I):
            print(_strip_shop_line(line))
    if a.post:
        print("post text ->", a.post)
    print("display sheet ->", disp)
    return 0

def toggle(enable):
    c = config()
    now = datetime.now(PT).isoformat(timespec="seconds")
    if enable and not c["fliff_enabled"]:
        for p in c.get("pauses", []):
            if not p.get("end"):
                p["end"] = now
        c["fliff_enabled"] = True
    elif not enable and c["fliff_enabled"]:
        c.setdefault("pauses", []).append({"start": now, "end": None})
        c["fliff_enabled"] = False
    atomic_text(CONFIG, json.dumps(c, indent=2) + "\n")

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "build":
        return build(sys.argv[2:])
    if cmd == "status":
        print("paused" if paused() else "enabled")
        return 0
    if cmd in ("enable", "disable"):
        toggle(cmd == "enable")
        print("paused" if paused() else "enabled")
        return 0
    if cmd == "clean":
        path = sys.argv[2] if len(sys.argv) > 2 else None
        text = open(path).read() if path else sys.stdin.read()
        lid = _list_id_from_name(path)
        sys.stdout.write(clean_text(text, lid) if paused() else drop_dk_list_wording(remove_price_band_display(strip_shop_at(text)), lid))
        return 0
    if cmd == "strip-band":
        text = open(sys.argv[2]).read() if len(sys.argv) > 2 else sys.stdin.read()
        sys.stdout.write(remove_price_band_display(text))
        return 0
    if cmd == "strip-shop-at":
        text = open(sys.argv[2]).read() if len(sys.argv) > 2 else sys.stdin.read()
        sys.stdout.write(strip_shop_at(text))
        return 0
    if cmd == "clean-new-post":
        # After the unpaused pipeline has read the original post for price capture.
        post = sys.argv[2]
        with open(post) as f:
            original = f.read()
        a = archive_path(post)
        os.makedirs(os.path.dirname(a), exist_ok=True)
        if not os.path.exists(a):
            shutil.copy2(post, a)
        atomic_text(post, add_post_market(drop_dk_list_wording(strip_shop_at(original), _list_id_from_name(post)), post))
        return 0
    if cmd == "render":
        ap = argparse.ArgumentParser()
        ap.add_argument("sheet"); ap.add_argument("--post"); ap.add_argument("--out"); ap.add_argument("--gate")
        ap.add_argument("--archive", action="store_true", help="replace a newly generated post and retain its original for paper tracking")
        a = ap.parse_args(sys.argv[2:])
        print(render(a.sheet, a.post, a.out, a.gate, a.archive))
        return 0
    sys.exit(__doc__)

if __name__ == "__main__":
    sys.exit(main())
