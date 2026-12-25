import csv

BASE = "/workspace/tester1-review/xcheck_analysis_20261222"
gs = list(csv.DictReader(open(f"{BASE}/majority/graded_sides.csv")))

def agg(rows):
    w = sum(1 for r in rows if r["result"] == "W")
    l = sum(1 for r in rows if r["result"] == "L")
    u = sum(float(r["units"]) for r in rows if r["result"] in ("W", "L"))
    n = w + l
    pct = 100.0 * w / n if n else 0.0
    roi = 100.0 * u / n if n else 0.0
    return f"{w}-{l} ({pct:.1f}%, {u:+.2f}u, {roi:+.1f}% ROI, n={n})"

valid = [r for r in gs if r["result"] in ("W", "L")]
in5 = [r for r in valid if int(r["agrees_n"]) >= 5 and r["in_band"] == "True"]
out5 = [r for r in valid if int(r["agrees_n"]) >= 5 and r["in_band"] == "False"]
in4 = [r for r in valid if int(r["agrees_n"]) == 4 and r["in_band"] == "True"]

print("5+ in-band overall:", agg(in5))
print("5+ out-of-band:", agg(out5))
print("4-of-7 in-band:", agg(in4))

print("\n=== BY SIDE & LINE (5+ in-band) ===")
for s in ("OVER", "UNDER"):
    print(f"  {s} overall:", agg([r for r in in5 if r["side"] == s]))
    for ln in sorted({r["line"] for r in in5 if r["side"] == s}, key=float):
        print(f"    {s} {ln}:", agg([r for r in in5 if r["side"] == s and r["line"] == ln]))

print("\n=== BY PRICE BAND & SIDE (5+ in-band) ===")
def pband(r):
    p = float(str(r["price"]).replace("+", ""))
    if p >= 100: return "+100+"
    if p >= -125: return "-101..-125"
    return "-126..-150"

for b in ("+100+", "-101..-125", "-126..-150"):
    sub = [r for r in in5 if pband(r) == b]
    print(f"  {b}:", agg(sub))
    for s in ("OVER", "UNDER"):
        print(f"    {b} {s}:", agg([r for r in sub if r["side"] == s]))

print("\n=== BY PASS SCORE (5+ in-band) ===")
for k in (5, 6, 7):
    sub = [r for r in in5 if int(r["agrees_n"]) == k]
    print(f"  {k} of 7:", agg(sub))
    for s in ("OVER", "UNDER"):
        sub_s = [r for r in sub if r["side"] == s]
        if sub_s:
            print(f"    {k} of 7 {s}:", agg(sub_s))

print("\n=== FORWARD DISPLAY FLAGS (Dec 7-21, 5+ in-band) ===")
fwd = [r for r in in5 if r["date"] >= "20261207"]
fwd_all = [r for r in valid if int(r["agrees_n"]) >= 5 and r["date"] >= "20261207"]
print("  All fwd 5+ in-band:", agg(fwd))
o25 = [r for r in fwd if "O25" in r.get("flags", "")]
print("  O25:", agg(o25))
print("    O25 D:", agg([r for r in o25 if r.get("pos") == "D"]))
print("    O25 F:", agg([r for r in o25 if r.get("pos") == "F"]))
hot_in = [r for r in fwd if "HOT" in r.get("flags", "")]
hot_all = [r for r in fwd_all if "HOT" in r.get("flags", "")]
print("  HOT (in-band):", agg(hot_in))
print("  HOT (all prices):", agg(hot_all))
no_flags = [r for r in fwd if not r.get("flags", "").strip()]
print("  No flags at all:", agg(no_flags))
clean = [r for r in fwd if r.get("clean") == "True"]
print("  CLEAN:", agg(clean))
ma = [r for r in fwd if "MODEL_AHEAD" in r.get("flags", "")]
print("  MODEL_AHEAD:", agg(ma))
g4 = [r for r in fwd if "GAME4" in r.get("flags", "")]
print("  GAME4:", agg(g4))

print("\n=== THREE RECORDS MD ===")
print(open(f"{BASE}/three_records.md").read())
