#!/usr/bin/env python3
"""Opponent D-unit feature for challenger v4 (paper only). Built from FREE on-ice data (pull_onice.py: shift charts + play-by-play).

For a game with opponent team O on date d:
  rate(D)   = shrunk 5v5 shots-on-goal-against per 60 on ice for each defenseman, from his prior games only
              (sog_a + lg_rate*K) / (toi5 + K), K = 6000 s of 5v5 ice time, league rate from all prior D.
  unit_today = weighted mean of rate(D) over O's projected D (stored DailyFaceoff d1/d2/d3, weights = D 5v5 TOI share by slot: pair 1/2/3).
  unit_usual = mean rate(D) of the D O actually used in its last 10 games, weighted by their 5v5 TOI.
  x_oppd_chg = ln(unit_today / unit_usual)   -> did O's defense change (a top-pair D out, a 7th D in)?
  x_oppd_lvl = ln(unit_today / league rate)  -> how leaky the projected D group is, by individual D (not team average)
Pairing identity (who skates with whom) comes from the slot (d1 = pair 1, ...) and from shift overlap; a forward line's actual matchup is not knowable
pregame (home team has last change), so the feature is the opponent's whole D group, not a line-by-line match. Unknown projected D (no stored DFO snapshot) -> 0, flagged.
"""
import glob, os
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
K_SEC = 6000.0
SLOT_W = {"d1": 0.38, "d2": 0.34, "d3": 0.28}      # share of D 5v5 ice time by DFO D slot (measured 18.5 / 16.9 / 13.8 min per D)


def load_onice():
    fs = glob.glob(os.path.join(HERE, "onice", "*.csv"))
    fs = [f for f in fs if os.path.getsize(f) > 60]            # games with no shift/PBP rows are empty files
    O = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()
    if O.empty: return O
    G = pd.concat([pd.read_pickle(f)[["gameId", "gameDate"]] for f in sorted(glob.glob(os.path.join(ROOT, "data", "s202[56].pkl")))]).drop_duplicates("gameId")
    O = O.merge(G, on="gameId", how="inner")
    return O[O.pos == "D"].sort_values(["gameDate", "gameId"]).reset_index(drop=True)


class OppD:
    def __init__(self, O=None):
        self.O = load_onice() if O is None else O
        O = self.O
        self.C = O.sort_values(["playerId", "gameDate"]).copy()
        g = self.C.groupby("playerId", sort=False)
        self.C["cum_sog"] = g.sog_a.cumsum(); self.C["cum_toi"] = g.toi5.cumsum()
        self.C = self.C[["playerId", "gameDate", "cum_sog", "cum_toi"]].drop_duplicates(["playerId", "gameDate"], keep="last").sort_values("gameDate")
        self.Cdt = self.C.assign(gameDate=pd.to_datetime(self.C.gameDate)).sort_values("gameDate")
        # league rate by date (prior), cumulative over all D-games
        d = O.groupby("gameDate")[["sog_a", "toi5"]].sum().sort_index().cumsum()
        self.lg = d.assign(rate=d.sog_a / d.toi5)["rate"]
        self.team_games = O.groupby(["team", "gameDate"]).gameId.first().reset_index().sort_values(["team", "gameDate"])

    def lg_rate(self, d):
        s = self.lg[self.lg.index < d]
        return float(s.iloc[-1]) if len(s) else np.nan

    def rates(self, pids, d):
        """shrunk prior rate (SOG against per second of 5v5) for each pid as of strictly before d."""
        lg = self.lg_rate(d)
        q = pd.DataFrame({"playerId": list(pids), "gameDate": pd.Timestamp(d)}).sort_values("gameDate")
        m = pd.merge_asof(q, self.Cdt, on="gameDate", by="playerId", allow_exact_matches=False, direction="backward")
        sog = m.cum_sog.fillna(0).values; toi = m.cum_toi.fillna(0).values
        return dict(zip(m.playerId.values, (sog + lg * K_SEC) / (toi + K_SEC))), lg

    def usual_unit(self, team, d):
        t = self.team_games[(self.team_games.team == team) & (self.team_games.gameDate < d)].tail(10)
        if t.empty: return None
        sub = self.O[(self.O.team == team) & (self.O.gameDate.isin(t.gameDate))]
        w = sub.groupby("playerId").toi5.sum()
        if w.sum() <= 0: return None
        r, lg = self.rates(w.index, d)
        return float(sum(r[p] * w[p] for p in w.index) / w.sum())

    def features(self, opp_team, d, dlineup):
        """dlineup: list of (nhl_id, slot) for the opponent's projected D (slots d1..d3). Returns (x_chg, x_lvl, known)."""
        if not dlineup: return 0.0, 0.0, 0
        w = np.array([SLOT_W.get(s, 0.0) for _, s in dlineup])
        r, lg = self.rates([p for p, _ in dlineup], d)
        if not np.isfinite(lg) or w.sum() == 0: return 0.0, 0.0, 0
        today = float(sum(r[p] * wi for (p, _), wi in zip(dlineup, w)) / w.sum())
        usual = self.usual_unit(opp_team, d)
        return (float(np.log(today / usual)) if usual else 0.0), float(np.log(today / lg)), 1


def add_features(rows, S, od=None):
    """rows: DataFrame [gameDate(iso), opp (team abbrev)]; S: C.load_slots() table. Adds x_oppd_chg, x_oppd_lvl, oppd_known."""
    od = od or OppD()
    cache = {}
    xs = []
    Sd = S[S.ev.isin(["d1", "d2", "d3"])]
    by = {k: list(zip(g.nhl_id.astype(int), g.ev)) for k, g in Sd.groupby(["date_iso", "team"])}
    for d, o in zip(rows.gameDate.values, rows.opp.values):
        key = (d, o)
        if key not in cache: cache[key] = od.features(o, d, by.get(key, []))
        xs.append(cache[key])
    rows = rows.copy()
    rows["x_oppd_chg"], rows["x_oppd_lvl"], rows["oppd_known"] = [x[0] for x in xs], [x[1] for x in xs], [x[2] for x in xs]
    return rows
