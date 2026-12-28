import numpy as np, pandas as pd
D = pd.read_csv("/workspace/nhl-sog/analysis/week_20261207/dataset.csv", dtype={"date": str, "list_id": str})
def u(price, res):
    if res == "W": return price/100 if price > 0 else 100/-price
    if res == "L": return -1.0
    return 0.0
D["u_re"] = [u(p, r) if pd.notna(p) else np.nan for p, r in zip(D.price, D.result)]
D["g"] = D.result.isin(["W", "L"])
D["price_b"] = pd.cut(D.price, [-1000, -150.5, -130.5, -100.5, 109.5, 1000], labels=["worse than -150", "-131..-150", "-101..-130", "+100..+109", "+110 or more"])
def band(p):
    if pd.isna(p): return "na"
    if p < -150: return "out (worse -150)"
    if p <= -131: return "-131..-150"
    if p <= -100: return "-100..-130"
    if p < 110: return "+101..+109"
    return "+110 or more"
D["price_band"] = D.price.apply(band)
def be(p): return 1/(1+(p/100 if p>0 else 100/-p))
def cell(sub, label=None):
    g = sub[sub.g]
    w = int((g.result == "W").sum()); l = int((g.result == "L").sum())
    pr = g[g.price.notna()]
    return {"cell": label, "n": len(g), "W-L": f"{w}-{l}", "hit%": round(100*w/(w+l), 1) if w+l else np.nan,
            "units": round(float(pr.u_re.sum()), 2), "BE%": round(100*np.mean([be(p) for p in pr.price]), 1) if len(pr) else np.nan,
            "ROI%": round(100*float(pr.u_re.sum())/len(pr), 1) if len(pr) else np.nan}
def table(sub, col, order=None):
    rows = []
    keys = order or sorted(sub[col].dropna().unique(), key=str)
    for k in keys:
        rows.append(cell(sub[sub[col] == k], f"{col}={k}"))
    return pd.DataFrame(rows)
