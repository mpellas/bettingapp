import {
  Page,
  Section,
  Text,
  Metrics,
  Callout,
  Segmented,
  Select,
  Input,
  Properties,
  Table,
  Rows,
  Grid,
  Bars,
  Scatter,
  Status,
  Divider,
  BackToTop,
  Floating,
  Fragment,
  useState,
  useMemo,
} from "grok/canvas";

interface Game {
  id: string;
  away: string;
  home: string;
  away_name: string;
  home_name: string;
  day: string;
  kickoff_pt: string;
  broadcast: string;
  venue: string;
  roof: string;
  div_game: boolean;
  away_rest: number;
  home_rest: number;
  odds_details: string;
  spread_home: number;
  total: number;
  h2h_2026: string;
}

interface Team {
  abbr: string;
  name: string;
  su: string;
  su_home: string;
  su_away: string;
  su_div: string;
  su_l5: string;
  su_streak: string;
  ats: string;
  ats_w: number;
  ats_l: number;
  ats_home: string;
  ats_away: string;
  ats_fav: string;
  ats_dog: string;
  ats_l5: string;
  ats_streak: string;
  ats_margin: number;
  ou: string;
  ou_o: number;
  ou_u: number;
  ou_home: string;
  ou_away: string;
  ou_l5: string;
  ou_streak: string;
  ou_margin: number;
  ppg: number;
  papg: number;
  diff: number;
  l5_ppg: number;
  l5_papg: number;
  l5_diff: number;
  l3_diff: number;
  off_epp: number;
  def_epp: number;
  net_epp: number;
  l5_net_epp: number;
  net_epa_rk: number;
  ypg: number;
  pass_ypg: number;
  rush_ypg: number;
  yds_all: number;
  pass_all: number;
  rush_all: number;
  to_diff: number;
  sacks_for: number;
  sacks_ag: number;
  qb: string;
  log5: string[];
}

const GAMES: Game[] = [
  { id: "HOU_PHI", away: "HOU", home: "PHI", away_name: "Houston Texans", home_name: "Philadelphia Eagles", day: "Thu Dec 24", kickoff_pt: "Thu Dec 24, 5:15 PM PT", broadcast: "Prime Video", venue: "Lincoln Financial Field", roof: "outdoors", div_game: false, away_rest: 4, home_rest: 5, odds_details: "HOU -7", spread_home: 7.0, total: 35.5, h2h_2026: "" },
  { id: "GB_CHI", away: "GB", home: "CHI", away_name: "Green Bay Packers", home_name: "Chicago Bears", day: "Fri Dec 25", kickoff_pt: "Fri Dec 25, 10:00 AM PT", broadcast: "Netflix", venue: "Soldier Field", roof: "outdoors", div_game: true, away_rest: 5, home_rest: 6, odds_details: "CHI -3.5", spread_home: -3.5, total: 48.5, h2h_2026: "W5: CHI 7 @ GB 31" },
  { id: "BUF_DEN", away: "BUF", home: "DEN", away_name: "Buffalo Bills", home_name: "Denver Broncos", day: "Fri Dec 25", kickoff_pt: "Fri Dec 25, 1:30 PM PT", broadcast: "Netflix", venue: "Empower Field at Mile High", roof: "outdoors", div_game: false, away_rest: 6, home_rest: 5, odds_details: "BUF -3", spread_home: 3.0, total: 52.5, h2h_2026: "" },
  { id: "LAR_SEA", away: "LAR", home: "SEA", away_name: "Los Angeles Rams", home_name: "Seattle Seahawks", day: "Fri Dec 25", kickoff_pt: "Fri Dec 25, 5:15 PM PT", broadcast: "Fox", venue: "Lumen Field", roof: "outdoors", div_game: true, away_rest: 5, home_rest: 6, odds_details: "SEA -3.5", spread_home: -3.5, total: 40.5, h2h_2026: "" },
  { id: "CIN_IND", away: "CIN", home: "IND", away_name: "Cincinnati Bengals", home_name: "Indianapolis Colts", day: "Sat Dec 26", kickoff_pt: "Sat Dec 26, 1:30 PM PT", broadcast: "NFL Net", venue: "Lucas Oil Stadium", roof: "dome", div_game: false, away_rest: 7, home_rest: 7, odds_details: "CIN -7", spread_home: 7.0, total: 53.5, h2h_2026: "" },
  { id: "WSH_MIN", away: "WSH", home: "MIN", away_name: "Washington Commanders", home_name: "Minnesota Vikings", day: "Sat Dec 26", kickoff_pt: "Sat Dec 26, 5:00 PM PT", broadcast: "NFL Net", venue: "U.S. Bank Stadium", roof: "dome", div_game: false, away_rest: 7, home_rest: 7, odds_details: "MIN -7", spread_home: -7.0, total: 42.5, h2h_2026: "" },
  { id: "TB_ATL", away: "TB", home: "ATL", away_name: "Tampa Bay Buccaneers", home_name: "Atlanta Falcons", day: "Sun Dec 27", kickoff_pt: "Sun Dec 27, 10:00 AM PT", broadcast: "CBS", venue: "Mercedes-Benz Stadium", roof: "dome", div_game: true, away_rest: 7, home_rest: 7, odds_details: "TB -3", spread_home: 3.0, total: 42.5, h2h_2026: "W8: ATL 0 @ TB 16" },
  { id: "LAC_MIA", away: "LAC", home: "MIA", away_name: "Los Angeles Chargers", home_name: "Miami Dolphins", day: "Sun Dec 27", kickoff_pt: "Sun Dec 27, 10:00 AM PT", broadcast: "Fox", venue: "Hard Rock Stadium", roof: "outdoors", div_game: false, away_rest: 10, home_rest: 7, odds_details: "LAC -4.5", spread_home: 4.5, total: 41.5, h2h_2026: "" },
  { id: "ARI_NO", away: "ARI", home: "NO", away_name: "Arizona Cardinals", home_name: "New Orleans Saints", day: "Sun Dec 27", kickoff_pt: "Sun Dec 27, 10:00 AM PT", broadcast: "Fox", venue: "Caesars Superdome", roof: "dome", div_game: false, away_rest: 7, home_rest: 7, odds_details: "NO -6", spread_home: -6.0, total: 44.5, h2h_2026: "" },
  { id: "NE_NYJ", away: "NE", home: "NYJ", away_name: "New England Patriots", home_name: "New York Jets", day: "Sun Dec 27", kickoff_pt: "Sun Dec 27, 10:00 AM PT", broadcast: "CBS", venue: "MetLife Stadium", roof: "outdoors", div_game: true, away_rest: 6, home_rest: 7, odds_details: "NYJ -1.5", spread_home: -1.5, total: 40.5, h2h_2026: "W6: NYJ 19 @ NE 26" },
  { id: "CAR_PIT", away: "CAR", home: "PIT", away_name: "Carolina Panthers", home_name: "Pittsburgh Steelers", day: "Sun Dec 27", kickoff_pt: "Sun Dec 27, 10:00 AM PT", broadcast: "Fox", venue: "Acrisure Stadium", roof: "outdoors", div_game: false, away_rest: 7, home_rest: 7, odds_details: "CAR -3", spread_home: 3.0, total: 42.5, h2h_2026: "" },
  { id: "CLE_BAL", away: "CLE", home: "BAL", away_name: "Cleveland Browns", home_name: "Baltimore Ravens", day: "Sun Dec 27", kickoff_pt: "Sun Dec 27, 10:00 AM PT", broadcast: "CBS", venue: "M&T Bank Stadium", roof: "outdoors", div_game: true, away_rest: 7, home_rest: 7, odds_details: "BAL -3", spread_home: -3.0, total: 40.5, h2h_2026: "W6: BAL 10 @ CLE 13" },
  { id: "TEN_LV", away: "TEN", home: "LV", away_name: "Tennessee Titans", home_name: "Las Vegas Raiders", day: "Sun Dec 27", kickoff_pt: "Sun Dec 27, 1:05 PM PT", broadcast: "Fox", venue: "Allegiant Stadium", roof: "dome", div_game: false, away_rest: 7, home_rest: 7, odds_details: "LV -3", spread_home: -3.0, total: 51.5, h2h_2026: "" },
  { id: "SF_KC", away: "SF", home: "KC", away_name: "San Francisco 49ers", home_name: "Kansas City Chiefs", day: "Sun Dec 27", kickoff_pt: "Sun Dec 27, 1:25 PM PT", broadcast: "CBS", venue: "Arrowhead Stadium", roof: "outdoors", div_game: false, away_rest: 10, home_rest: 6, odds_details: "SF -3", spread_home: 3.0, total: 46.5, h2h_2026: "" },
  { id: "JAX_DAL", away: "JAX", home: "DAL", away_name: "Jacksonville Jaguars", home_name: "Dallas Cowboys", day: "Sun Dec 27", kickoff_pt: "Sun Dec 27, 5:20 PM PT", broadcast: "NBC", venue: "AT&T Stadium", roof: "dome", div_game: false, away_rest: 7, home_rest: 7, odds_details: "JAX -3.5", spread_home: 3.5, total: 54.5, h2h_2026: "" },
  { id: "NYG_DET", away: "NYG", home: "DET", away_name: "New York Giants", home_name: "Detroit Lions", day: "Mon Dec 28", kickoff_pt: "Mon Dec 28, 5:15 PM PT", broadcast: "ESPN", venue: "Ford Field", roof: "dome", div_game: false, away_rest: 8, home_rest: 8, odds_details: "DET -6", spread_home: -6.0, total: 50.5, h2h_2026: "" },
];

const TEAMS: Record<string, Team> = {
  ARI: { abbr: "ARI", name: "Arizona Cardinals", su: "4-10", su_home: "1-6", su_away: "3-4", su_div: "1-4", su_l5: "1-4", su_streak: "L1", ats: "5-9", ats_w: 5, ats_l: 9, ats_home: "1-6", ats_away: "4-3", ats_fav: "0-1", ats_dog: "5-8", ats_l5: "1-4", ats_streak: "L1", ats_margin: -4.8, ou: "10-4", ou_o: 10, ou_u: 4, ou_home: "6-1", ou_away: "4-3", ou_l5: "5-0", ou_streak: "O5", ou_margin: 3.9, ppg: 18.6, papg: 30.2, diff: -11.6, l5_ppg: 16.6, l5_papg: 33.6, l5_diff: -17.0, l3_diff: -10.0, off_epp: -0.063, def_epp: 0.087, net_epp: -0.15, l5_net_epp: -0.255, net_epa_rk: 30, ypg: 340.7, pass_ypg: 238.4, rush_ypg: 102.4, yds_all: 372.4, pass_all: 247.3, rush_all: 125.1, to_diff: -6, sacks_for: 26, sacks_ag: 38, qb: "Kedon Slovis", log5: ["W10 vs LAR L 6-34 (ATS L, O)", "W11 @ KC L 7-34 (ATS L, O)", "W12 vs WSH L 17-27 (ATS L, O)", "W13 vs PHI W 39-38 (ATS W, O)", "W15 vs NYJ L 14-35 (ATS L, O)"] },
  ATL: { abbr: "ATL", name: "Atlanta Falcons", su: "4-10", su_home: "1-6", su_away: "3-4", su_div: "1-2", su_l5: "1-4", su_streak: "W1", ats: "4-10", ats_w: 4, ats_l: 10, ats_home: "1-6", ats_away: "3-4", ats_fav: "0-1", ats_dog: "4-9", ats_l5: "1-4", ats_streak: "W1", ats_margin: -3.3, ou: "7-7", ou_o: 7, ou_u: 7, ou_home: "3-4", ou_away: "4-3", ou_l5: "3-2", ou_streak: "U1", ou_margin: -1.7, ppg: 18.7, papg: 25.3, diff: -6.6, l5_ppg: 14.8, l5_papg: 26.2, l5_diff: -11.4, l3_diff: -7.0, off_epp: -0.061, def_epp: 0.036, net_epp: -0.097, l5_net_epp: -0.154, net_epa_rk: 26, ypg: 349.2, pass_ypg: 228.1, rush_ypg: 121.1, yds_all: 373.2, pass_all: 255.9, rush_all: 117.4, to_diff: -10, sacks_for: 27, sacks_ag: 26, qb: "Andy Dalton", log5: ["W10 vs KC L 13-35 (ATS L, O)", "W12 @ MIN L 14-28 (ATS L, O)", "W13 vs DET L 12-20 (ATS L, U)", "W14 @ CLE L 13-27 (ATS L, O)", "W15 @ WSH W 22-21 (ATS W, U)"] },
  BAL: { abbr: "BAL", name: "Baltimore Ravens", su: "4-9-1", su_home: "1-5", su_away: "3-4-1", su_div: "0-2-1", su_l5: "0-4-1", su_streak: "T1", ats: "5-8-1", ats_w: 5, ats_l: 8, ats_home: "0-6", ats_away: "5-2-1", ats_fav: "1-5-1", ats_dog: "4-3", ats_l5: "3-2", ats_streak: "W1", ats_margin: -4.5, ou: "9-5", ou_o: 9, ou_u: 5, ou_home: "4-2", ou_away: "5-3", ou_l5: "4-1", ou_streak: "U1", ou_margin: 3.3, ppg: 22.1, papg: 26.1, diff: -4.0, l5_ppg: 24.2, l5_papg: 26.0, l5_diff: -1.8, l3_diff: -1.3, off_epp: 0.014, def_epp: 0.035, net_epp: -0.021, l5_net_epp: 0.023, net_epa_rk: 22, ypg: 364.6, pass_ypg: 241.6, rush_ypg: 123.0, yds_all: 362.1, pass_all: 259.9, rush_all: 102.2, to_diff: -8, sacks_for: 37, sacks_ag: 31, qb: "Jacoby Brissett", log5: ["W10 vs LAC L 20-23 (ATS L, O)", "W11 @ CAR L 33-35 (ATS W, O)", "W12 @ HOU L 23-26 (ATS W, O)", "W14 vs TB L 32-33 (ATS L, O)", "W15 @ PIT T 13-13 (ATS W, U)"] },
  BUF: { abbr: "BUF", name: "Buffalo Bills", su: "12-2", su_home: "6-1", su_away: "6-1", su_div: "2-2", su_l5: "4-1", su_streak: "W2", ats: "10-3-1", ats_w: 10, ats_l: 3, ats_home: "5-1-1", ats_away: "5-2", ats_fav: "9-3-1", ats_dog: "1-0", ats_l5: "3-1-1", ats_streak: "W2", ats_margin: 3.1, ou: "8-6", ou_o: 8, ou_u: 6, ou_home: "3-4", ou_away: "5-2", ou_l5: "3-2", ou_streak: "O3", ou_margin: 2.1, ppg: 30.3, papg: 22.1, diff: 8.2, l5_ppg: 27.4, l5_papg: 22.0, l5_diff: 5.4, l3_diff: 2.3, off_epp: 0.126, def_epp: 0.021, net_epp: 0.106, l5_net_epp: 0.032, net_epa_rk: 4, ypg: 404.6, pass_ypg: 256.1, rush_ypg: 148.5, yds_all: 368.9, pass_all: 268.4, rush_all: 100.5, to_diff: -6, sacks_for: 35, sacks_ag: 26, qb: "Josh Allen", log5: ["W11 vs MIA W 26-9 (ATS W, U)", "W12 vs KC W 13-10 (ATS P, U)", "W13 @ NE L 24-26 (ATS L, O)", "W14 @ GB W 40-37 (ATS W, O)", "W15 vs CHI W 34-28 (ATS W, O)"] },
  CAR: { abbr: "CAR", name: "Carolina Panthers", su: "8-6", su_home: "4-3", su_away: "4-3", su_div: "4-1", su_l5: "4-1", su_streak: "W2", ats: "7-7", ats_w: 7, ats_l: 7, ats_home: "3-4", ats_away: "4-3", ats_fav: "3-3", ats_dog: "4-4", ats_l5: "3-2", ats_streak: "W2", ats_margin: 3.0, ou: "9-5", ou_o: 9, ou_u: 5, ou_home: "7-0", ou_away: "2-5", ou_l5: "5-0", ou_streak: "O5", ou_margin: 9.7, ppg: 29.0, papg: 26.7, diff: 2.3, l5_ppg: 37.4, l5_papg: 27.6, l5_diff: 9.8, l3_diff: 9.7, off_epp: 0.089, def_epp: 0.05, net_epp: 0.039, l5_net_epp: 0.115, net_epa_rk: 11, ypg: 417.1, pass_ypg: 298.4, rush_ypg: 118.8, yds_all: 390.4, pass_all: 266.9, rush_all: 123.4, to_diff: 10, sacks_for: 29, sacks_ag: 40, qb: "Bryce Young", log5: ["W11 vs BAL W 35-33 (ATS L, O)", "W12 @ TB W 38-20 (ATS W, O)", "W13 @ MIN L 17-30 (ATS L, O)", "W14 vs NO W 52-35 (ATS W, O)", "W15 vs CIN W 45-20 (ATS W, O)"] },
  CHI: { abbr: "CHI", name: "Chicago Bears", su: "11-3", su_home: "6-1", su_away: "5-2", su_div: "1-2", su_l5: "4-1", su_streak: "L1", ats: "8-6", ats_w: 8, ats_l: 6, ats_home: "4-3", ats_away: "4-3", ats_fav: "6-5", ats_dog: "2-1", ats_l5: "2-3", ats_streak: "L2", ats_margin: 2.9, ou: "8-6", ou_o: 8, ou_u: 6, ou_home: "2-5", ou_away: "6-1", ou_l5: "3-2", ou_streak: "O2", ou_margin: 1.3, ppg: 27.5, papg: 21.3, diff: 6.2, l5_ppg: 28.8, l5_papg: 22.8, l5_diff: 6.0, l3_diff: 6.0, off_epp: 0.049, def_epp: -0.014, net_epp: 0.063, l5_net_epp: 0.083, net_epa_rk: 8, ypg: 415.9, pass_ypg: 280.9, rush_ypg: 135.0, yds_all: 372.4, pass_all: 260.6, rush_all: 111.9, to_diff: -4, sacks_for: 40, sacks_ag: 33, qb: "Caleb Williams", log5: ["W11 vs NO W 21-13 (ATS L, U)", "W12 @ DET W 39-35 (ATS W, O)", "W13 vs JAX W 27-9 (ATS W, U)", "W14 @ MIA W 29-23 (ATS L, O)", "W15 @ BUF L 28-34 (ATS L, O)"] },
  CIN: { abbr: "CIN", name: "Cincinnati Bengals", su: "9-5", su_home: "5-1", su_away: "4-4", su_div: "2-2", su_l5: "2-3", su_streak: "L1", ats: "7-6-1", ats_w: 7, ats_l: 6, ats_home: "4-2", ats_away: "3-4-1", ats_fav: "5-6-1", ats_dog: "2-0", ats_l5: "2-3", ats_streak: "L1", ats_margin: 0.0, ou: "8-6", ou_o: 8, ou_u: 6, ou_home: "4-2", ou_away: "4-4", ou_l5: "2-3", ou_streak: "O2", ou_margin: 1.2, ppg: 26.9, papg: 22.6, diff: 4.4, l5_ppg: 19.8, l5_papg: 24.6, l5_diff: -4.8, l3_diff: -10.7, off_epp: 0.089, def_epp: 0.037, net_epp: 0.052, l5_net_epp: -0.099, net_epa_rk: 10, ypg: 389.5, pass_ypg: 302.6, rush_ypg: 86.9, yds_all: 390.9, pass_all: 265.1, rush_all: 125.7, to_diff: 4, sacks_for: 36, sacks_ag: 29, qb: "Joe Burrow", log5: ["W11 @ WSH L 20-22 (ATS L, U)", "W12 vs NO W 19-9 (ATS W, U)", "W13 @ CLE L 10-27 (ATS L, U)", "W14 vs KC W 30-20 (ATS W, O)", "W15 @ CAR L 20-45 (ATS L, O)"] },
  CLE: { abbr: "CLE", name: "Cleveland Browns", su: "8-6", su_home: "6-1", su_away: "2-5", su_div: "3-1", su_l5: "3-2", su_streak: "L1", ats: "9-5", ats_w: 9, ats_l: 5, ats_home: "6-1", ats_away: "3-4", ats_fav: "2-1", ats_dog: "7-4", ats_l5: "3-2", ats_streak: "L1", ats_margin: 1.9, ou: "7-7", ou_o: 7, ou_u: 7, ou_home: "3-4", ou_away: "4-3", ou_l5: "2-3", ou_streak: "U1", ou_margin: -0.4, ppg: 19.1, papg: 20.0, diff: -0.9, l5_ppg: 21.4, l5_papg: 16.8, l5_diff: 4.6, l3_diff: 7.7, off_epp: -0.014, def_epp: -0.009, net_epp: -0.005, l5_net_epp: 0.069, net_epa_rk: 17, ypg: 366.8, pass_ypg: 260.0, rush_ypg: 106.8, yds_all: 351.8, pass_all: 238.1, rush_all: 113.6, to_diff: -2, sacks_for: 40, sacks_ag: 50, qb: "Shedeur Sanders", log5: ["W10 vs HOU W 27-24 (ATS W, O)", "W12 vs LV L 13-16 (ATS L, U)", "W13 vs CIN W 27-10 (ATS W, U)", "W14 vs ATL W 27-13 (ATS W, O)", "W15 @ NYG L 13-21 (ATS L, U)"] },
  DAL: { abbr: "DAL", name: "Dallas Cowboys", su: "5-9", su_home: "2-5", su_away: "3-4", su_div: "2-2", su_l5: "1-4", su_streak: "L3", ats: "4-9-1", ats_w: 4, ats_l: 9, ats_home: "2-4-1", ats_away: "2-5", ats_fav: "3-6", ats_dog: "1-3-1", ats_l5: "1-4", ats_streak: "L3", ats_margin: -2.8, ou: "10-4", ou_o: 10, ou_u: 4, ou_home: "6-1", ou_away: "4-3", ou_l5: "4-1", ou_streak: "O1", ou_margin: 7.8, ppg: 29.1, papg: 29.8, diff: -0.6, l5_ppg: 32.4, l5_papg: 36.2, l5_diff: -3.8, l3_diff: -11.3, off_epp: 0.122, def_epp: 0.123, net_epp: -0.002, l5_net_epp: -0.027, net_epa_rk: 16, ypg: 384.8, pass_ypg: 275.9, rush_ypg: 108.9, yds_all: 410.2, pass_all: 257.9, rush_all: 152.4, to_diff: -4, sacks_for: 33, sacks_ag: 23, qb: "Dak Prescott", log5: ["W10 vs SF L 40-46 (ATS L, O)", "W11 vs TEN W 51-30 (ATS W, O)", "W12 vs PHI L 38-39 (ATS L, O)", "W13 @ SEA L 10-36 (ATS L, U)", "W15 @ LAR L 23-30 (ATS L, O)"] },
  DEN: { abbr: "DEN", name: "Denver Broncos", su: "11-3", su_home: "6-0", su_away: "5-3", su_div: "4-1", su_l5: "4-1", su_streak: "W3", ats: "9-5", ats_w: 9, ats_l: 5, ats_home: "6-0", ats_away: "3-5", ats_fav: "8-3", ats_dog: "1-2", ats_l5: "2-3", ats_streak: "L2", ats_margin: -0.9, ou: "8-6", ou_o: 8, ou_u: 6, ou_home: "4-2", ou_away: "4-4", ou_l5: "4-1", ou_streak: "O3", ou_margin: 2.8, ppg: 24.1, papg: 21.4, diff: 2.7, l5_ppg: 27.8, l5_papg: 22.6, l5_diff: 5.2, l3_diff: 11.3, off_epp: 0.001, def_epp: -0.013, net_epp: 0.014, l5_net_epp: 0.07, net_epa_rk: 13, ypg: 318.4, pass_ypg: 226.0, rush_ypg: 92.4, yds_all: 374.0, pass_all: 249.9, rush_all: 124.1, to_diff: 2, sacks_for: 42, sacks_ag: 19, qb: "Bo Nix", log5: ["W11 vs LV W 38-24 (ATS W, O)", "W12 @ PIT L 5-27 (ATS L, U)", "W13 vs MIA W 41-10 (ATS W, O)", "W14 @ NYJ W 24-22 (ATS L, O)", "W15 @ LV W 31-30 (ATS L, O)"] },
  DET: { abbr: "DET", name: "Detroit Lions", su: "11-3", su_home: "7-1", su_away: "4-2", su_div: "3-1", su_l5: "4-1", su_streak: "W3", ats: "7-6-1", ats_w: 7, ats_l: 6, ats_home: "3-4-1", ats_away: "4-2", ats_fav: "6-4-1", ats_dog: "1-2", ats_l5: "3-2", ats_streak: "W1", ats_margin: 2.4, ou: "9-5", ou_o: 9, ou_u: 5, ou_home: "5-3", ou_away: "4-2", ou_l5: "4-1", ou_streak: "O2", ou_margin: -0.3, ppg: 28.6, papg: 22.8, diff: 5.9, l5_ppg: 28.8, l5_papg: 24.0, l5_diff: 4.8, l3_diff: 6.0, off_epp: 0.105, def_epp: 0.033, net_epp: 0.073, l5_net_epp: 0.068, net_epa_rk: 7, ypg: 417.1, pass_ypg: 281.9, rush_ypg: 135.3, yds_all: 382.1, pass_all: 290.6, rush_all: 91.5, to_diff: 6, sacks_for: 52, sacks_ag: 27, qb: "Jared Goff", log5: ["W11 vs TB W 31-21 (ATS W, O)", "W12 vs CHI L 35-39 (ATS L, O)", "W13 @ ATL W 20-12 (ATS W, U)", "W14 vs TEN W 31-24 (ATS L, O)", "W15 @ MIN W 27-24 (ATS W, O)"] },
  GB: { abbr: "GB", name: "Green Bay Packers", su: "8-6", su_home: "4-3", su_away: "4-3", su_div: "1-3", su_l5: "2-3", su_streak: "W1", ats: "7-6-1", ats_w: 7, ats_l: 6, ats_home: "4-3", ats_away: "3-3-1", ats_fav: "3-3-1", ats_dog: "4-3", ats_l5: "2-3", ats_streak: "W1", ats_margin: 0.1, ou: "5-9", ou_o: 5, ou_u: 9, ou_home: "2-5", ou_away: "3-4", ou_l5: "2-3", ou_streak: "U1", ou_margin: 0.2, ppg: 24.1, papg: 22.4, diff: 1.6, l5_ppg: 24.2, l5_papg: 24.6, l5_diff: -0.4, l3_diff: 10.3, off_epp: 0.05, def_epp: -0.009, net_epp: 0.059, l5_net_epp: 0.031, net_epa_rk: 9, ypg: 371.7, pass_ypg: 292.0, rush_ypg: 79.7, yds_all: 355.3, pass_all: 225.5, rush_all: 129.8, to_diff: 7, sacks_for: 38, sacks_ag: 30, qb: "Jordan Love", log5: ["W10 vs MIN L 10-30 (ATS L, U)", "W12 @ LAR L 13-26 (ATS L, U)", "W13 @ NO W 33-20 (ATS W, O)", "W14 vs BUF L 37-40 (ATS L, O)", "W15 vs MIA W 28-7 (ATS W, U)"] },
  HOU: { abbr: "HOU", name: "Houston Texans", su: "5-9", su_home: "2-5", su_away: "3-4", su_div: "3-2", su_l5: "2-3", su_streak: "L3", ats: "4-10", ats_w: 4, ats_l: 10, ats_home: "1-6", ats_away: "3-4", ats_fav: "3-9", ats_dog: "1-1", ats_l5: "1-4", ats_streak: "L4", ats_margin: -2.1, ou: "7-7", ou_o: 7, ou_u: 7, ou_home: "4-3", ou_away: "3-4", ou_l5: "1-4", ou_streak: "U3", ou_margin: 1.6, ppg: 23.1, papg: 21.1, diff: 2.0, l5_ppg: 18.2, l5_papg: 15.4, l5_diff: 2.8, l3_diff: -4.0, off_epp: 0.007, def_epp: -0.012, net_epp: 0.019, l5_net_epp: -0.006, net_epa_rk: 12, ypg: 366.5, pass_ypg: 281.2, rush_ypg: 85.3, yds_all: 358.1, pass_all: 246.3, rush_all: 111.9, to_diff: 1, sacks_for: 39, sacks_ag: 30, qb: "C.J. Stroud", log5: ["W11 vs IND W 26-3 (ATS W, U)", "W12 vs BAL W 26-23 (ATS L, O)", "W13 @ PIT L 10-13 (ATS L, U)", "W14 @ WSH L 19-22 (ATS L, U)", "W15 vs JAX L 10-16 (ATS L, U)"] },
  IND: { abbr: "IND", name: "Indianapolis Colts", su: "4-10", su_home: "2-4", su_away: "2-6", su_div: "1-4", su_l5: "2-3", su_streak: "L1", ats: "7-7", ats_w: 7, ats_l: 7, ats_home: "3-3", ats_away: "4-4", ats_fav: "1-2", ats_dog: "6-5", ats_l5: "2-3", ats_streak: "L1", ats_margin: -2.0, ou: "7-7", ou_o: 7, ou_u: 7, ou_home: "4-2", ou_away: "3-5", ou_l5: "2-3", ou_streak: "U2", ou_margin: 1.0, ppg: 20.1, papg: 25.1, diff: -4.9, l5_ppg: 19.6, l5_papg: 20.4, l5_diff: -0.8, l3_diff: 5.7, off_epp: -0.071, def_epp: 0.017, net_epp: -0.087, l5_net_epp: 0.027, net_epa_rk: 25, ypg: 320.7, pass_ypg: 196.0, rush_ypg: 124.7, yds_all: 378.2, pass_all: 246.7, rush_all: 131.5, to_diff: -12, sacks_for: 35, sacks_ag: 32, qb: "Anthony Richardson", log5: ["W10 vs MIA W 24-22 (ATS L, O)", "W11 @ HOU L 3-26 (ATS L, U)", "W12 vs NYG L 30-34 (ATS W, O)", "W14 @ PHI W 27-0 (ATS W, U)", "W15 @ TEN L 14-20 (ATS L, U)"] },
  JAX: { abbr: "JAX", name: "Jacksonville Jaguars", su: "10-4", su_home: "6-1", su_away: "4-3", su_div: "4-1", su_l5: "3-2", su_streak: "W2", ats: "9-5", ats_w: 9, ats_l: 5, ats_home: "5-2", ats_away: "4-3", ats_fav: "7-3", ats_dog: "2-2", ats_l5: "3-2", ats_streak: "W2", ats_margin: 5.6, ou: "6-8", ou_o: 6, ou_u: 8, ou_home: "4-3", ou_away: "2-5", ou_l5: "1-4", ou_streak: "U3", ou_margin: -0.3, ppg: 26.9, papg: 16.6, diff: 10.2, l5_ppg: 21.4, l5_papg: 17.8, l5_diff: 3.6, l3_diff: 2.0, off_epp: 0.063, def_epp: -0.116, net_epp: 0.179, l5_net_epp: 0.08, net_epa_rk: 2, ypg: 361.8, pass_ypg: 245.2, rush_ypg: 116.6, yds_all: 328.8, pass_all: 243.6, rush_all: 85.1, to_diff: 5, sacks_for: 27, sacks_ag: 21, qb: "Trevor Lawrence", log5: ["W11 @ NYG L 18-23 (ATS L, U)", "W12 vs TEN W 37-20 (ATS W, O)", "W13 @ CHI L 9-27 (ATS L, U)", "W14 vs PIT W 27-9 (ATS W, U)", "W15 @ HOU W 16-10 (ATS W, U)"] },
  KC: { abbr: "KC", name: "Kansas City Chiefs", su: "9-5", su_home: "5-1", su_away: "4-4", su_div: "3-1", su_l5: "2-3", su_streak: "L2", ats: "7-6-1", ats_w: 7, ats_l: 6, ats_home: "4-2", ats_away: "3-4-1", ats_fav: "6-4", ats_dog: "1-2-1", ats_l5: "2-2-1", ats_streak: "L2", ats_margin: 2.6, ou: "7-7", ou_o: 7, ou_u: 7, ou_home: "3-3", ou_away: "4-4", ou_l5: "3-2", ou_streak: "O2", ou_margin: -3.1, ppg: 24.1, papg: 17.1, diff: 7.1, l5_ppg: 20.2, l5_papg: 16.6, l5_diff: 3.6, l3_diff: -2.0, off_epp: 0.087, def_epp: -0.065, net_epp: 0.152, l5_net_epp: 0.102, net_epa_rk: 3, ypg: 385.6, pass_ypg: 260.9, rush_ypg: 124.7, yds_all: 328.9, pass_all: 221.4, rush_all: 107.4, to_diff: 5, sacks_for: 31, sacks_ag: 18, qb: "Patrick Mahomes", log5: ["W11 vs ARI W 34-7 (ATS W, O)", "W12 @ BUF L 10-13 (ATS P, U)", "W13 @ LAR W 17-10 (ATS W, U)", "W14 @ CIN L 20-30 (ATS L, O)", "W15 vs NE L 20-23 (ATS L, O)"] },
  LAC: { abbr: "LAC", name: "Los Angeles Chargers", su: "2-12", su_home: "0-7", su_away: "2-5", su_div: "1-3", su_l5: "1-4", su_streak: "L1", ats: "2-11-1", ats_w: 2, ats_l: 11, ats_home: "0-7", ats_away: "2-4-1", ats_fav: "0-3", ats_dog: "2-8-1", ats_l5: "1-4", ats_streak: "L1", ats_margin: -5.2, ou: "7-7", ou_o: 7, ou_u: 7, ou_home: "4-3", ou_away: "3-4", ou_l5: "4-1", ou_streak: "O2", ou_margin: 0.9, ppg: 18.0, papg: 26.4, diff: -8.4, l5_ppg: 21.6, l5_papg: 26.2, l5_diff: -4.6, l3_diff: 1.7, off_epp: -0.103, def_epp: 0.044, net_epp: -0.147, l5_net_epp: -0.1, net_epa_rk: 29, ypg: 336.1, pass_ypg: 221.2, rush_ypg: 114.9, yds_all: 373.6, pass_all: 255.1, rush_all: 118.5, to_diff: -8, sacks_for: 27, sacks_ag: 50, qb: "Justin Herbert", log5: ["W11 vs NYJ L 24-27 (ATS L, O)", "W12 vs NE L 10-35 (ATS L, O)", "W13 @ TB L 12-20 (ATS L, U)", "W14 @ LV W 41-18 (ATS W, O)", "W15 vs SF L 21-31 (ATS L, O)"] },
  LAR: { abbr: "LAR", name: "Los Angeles Rams", su: "8-6", su_home: "4-4", su_away: "4-2", su_div: "1-3", su_l5: "3-2", su_streak: "W1", ats: "8-6", ats_w: 8, ats_l: 6, ats_home: "4-4", ats_away: "4-2", ats_fav: "8-4", ats_dog: "0-2", ats_l5: "3-2", ats_streak: "W1", ats_margin: 0.2, ou: "6-8", ou_o: 6, ou_u: 8, ou_home: "2-6", ou_away: "4-2", ou_l5: "2-3", ou_streak: "O1", ou_margin: -4.5, ppg: 23.3, papg: 19.1, diff: 4.2, l5_ppg: 22.4, l5_papg: 17.2, l5_diff: 5.2, l3_diff: -5.0, off_epp: 0.058, def_epp: -0.042, net_epp: 0.1, l5_net_epp: 0.037, net_epa_rk: 5, ypg: 394.3, pass_ypg: 249.9, rush_ypg: 144.4, yds_all: 316.1, pass_all: 217.9, rush_all: 98.2, to_diff: -1, sacks_for: 26, sacks_ag: 23, qb: "Matthew Stafford", log5: ["W10 @ ARI W 34-6 (ATS W, O)", "W12 vs GB W 26-13 (ATS W, U)", "W13 vs KC L 10-17 (ATS L, U)", "W14 @ SF L 12-27 (ATS L, U)", "W15 vs DAL W 30-23 (ATS W, O)"] },
  LV: { abbr: "LV", name: "Las Vegas Raiders", su: "5-9", su_home: "1-6", su_away: "4-3", su_div: "1-4", su_l5: "1-4", su_streak: "L2", ats: "8-6", ats_w: 8, ats_l: 6, ats_home: "4-3", ats_away: "4-3", ats_fav: "1-1", ats_dog: "7-5", ats_l5: "2-3", ats_streak: "W1", ats_margin: -0.8, ou: "10-4", ou_o: 10, ou_u: 4, ou_home: "5-2", ou_away: "5-2", ou_l5: "3-2", ou_streak: "O2", ou_margin: 8.7, ppg: 24.2, papg: 29.4, diff: -5.2, l5_ppg: 20.2, l5_papg: 28.8, l5_diff: -8.6, l3_diff: -7.0, off_epp: 0.001, def_epp: 0.104, net_epp: -0.103, l5_net_epp: -0.157, net_epa_rk: 27, ypg: 356.1, pass_ypg: 267.9, rush_ypg: 88.1, yds_all: 403.8, pass_all: 267.9, rush_all: 135.9, to_diff: 7, sacks_for: 29, sacks_ag: 40, qb: "Fernando Mendoza", log5: ["W10 vs SEA L 13-21 (ATS L, U)", "W11 @ DEN L 24-38 (ATS L, O)", "W12 @ CLE W 16-13 (ATS W, U)", "W14 vs LAC L 18-41 (ATS L, O)", "W15 vs DEN L 30-31 (ATS W, O)"] },
  MIA: { abbr: "MIA", name: "Miami Dolphins", su: "1-13", su_home: "0-6", su_away: "1-7", su_div: "1-3", su_l5: "0-5", su_streak: "L8", ats: "5-8-1", ats_w: 5, ats_l: 8, ats_home: "2-3-1", ats_away: "3-5", ats_fav: "0-0", ats_dog: "5-8-1", ats_l5: "1-4", ats_streak: "L1", ats_margin: -2.0, ou: "7-7", ou_o: 7, ou_u: 7, ou_home: "3-3", ou_away: "4-4", ou_l5: "2-3", ou_streak: "U1", ou_margin: -0.6, ppg: 14.9, papg: 26.5, diff: -11.6, l5_ppg: 12.2, l5_papg: 29.4, l5_diff: -17.2, l3_diff: -19.3, off_epp: -0.092, def_epp: 0.07, net_epp: -0.162, l5_net_epp: -0.245, net_epa_rk: 32, ypg: 306.5, pass_ypg: 204.8, rush_ypg: 101.7, yds_all: 357.4, pass_all: 239.6, rush_all: 117.8, to_diff: -1, sacks_for: 22, sacks_ag: 44, qb: "Kyle McCord", log5: ["W11 @ BUF L 9-26 (ATS L, U)", "W12 vs NYJ L 12-23 (ATS L, U)", "W13 @ DEN L 10-41 (ATS L, O)", "W14 vs CHI L 23-29 (ATS W, O)", "W15 @ GB L 7-28 (ATS L, U)"] },
  MIN: { abbr: "MIN", name: "Minnesota Vikings", su: "10-4", su_home: "5-2", su_away: "5-2", su_div: "3-2", su_l5: "3-2", su_streak: "L1", ats: "7-7", ats_w: 7, ats_l: 7, ats_home: "3-4", ats_away: "4-3", ats_fav: "5-4", ats_dog: "2-3", ats_l5: "2-3", ats_streak: "L2", ats_margin: 1.8, ou: "5-9", ou_o: 5, ou_u: 9, ou_home: "4-3", ou_away: "1-6", ou_l5: "4-1", ou_streak: "O1", ou_margin: -7.4, ppg: 19.9, papg: 16.3, diff: 3.6, l5_ppg: 20.4, l5_papg: 20.4, l5_diff: 0.0, l3_diff: 3.7, off_epp: -0.06, def_epp: -0.073, net_epp: 0.013, l5_net_epp: -0.016, net_epa_rk: 14, ypg: 337.2, pass_ypg: 234.6, rush_ypg: 102.6, yds_all: 330.4, pass_all: 220.6, rush_all: 109.9, to_diff: 2, sacks_for: 48, sacks_ag: 39, qb: "Kirk Cousins", log5: ["W11 @ SF L 10-35 (ATS L, O)", "W12 vs ATL W 28-14 (ATS W, O)", "W13 vs CAR W 30-17 (ATS W, O)", "W14 @ NE W 10-9 (ATS L, U)", "W15 vs DET L 24-27 (ATS L, O)"] },
  NE: { abbr: "NE", name: "New England Patriots", su: "8-6", su_home: "4-2", su_away: "4-4", su_div: "4-0", su_l5: "3-2", su_streak: "W1", ats: "7-6-1", ats_w: 7, ats_l: 6, ats_home: "4-2", ats_away: "3-4-1", ats_fav: "3-3", ats_dog: "4-3-1", ats_l5: "4-1", ats_streak: "W4", ats_margin: 1.5, ou: "9-5", ou_o: 9, ou_u: 5, ou_home: "4-2", ou_away: "5-3", ou_l5: "3-2", ou_streak: "O1", ou_margin: 0.4, ppg: 22.4, papg: 21.9, diff: 0.6, l5_ppg: 20.6, l5_papg: 19.8, l5_diff: 0.8, l3_diff: 1.3, off_epp: 0.02, def_epp: 0.012, net_epp: 0.008, l5_net_epp: -0.015, net_epa_rk: 15, ypg: 372.1, pass_ypg: 257.7, rush_ypg: 114.4, yds_all: 365.1, pass_all: 253.0, rush_all: 112.1, to_diff: -7, sacks_for: 33, sacks_ag: 40, qb: "Tommy DeVito", log5: ["W10 @ DET L 10-35 (ATS L, U)", "W12 @ LAC W 35-10 (ATS W, O)", "W13 vs BUF W 26-24 (ATS W, O)", "W14 vs MIN L 9-10 (ATS W, U)", "W15 @ KC W 23-20 (ATS W, O)"] },
  NO: { abbr: "NO", name: "New Orleans Saints", su: "4-10", su_home: "1-6", su_away: "3-4", su_div: "1-3", su_l5: "1-4", su_streak: "W1", ats: "5-9", ats_w: 5, ats_l: 9, ats_home: "0-7", ats_away: "5-2", ats_fav: "1-4", ats_dog: "4-5", ats_l5: "2-3", ats_streak: "W1", ats_margin: -1.5, ou: "8-6", ou_o: 8, ou_u: 6, ou_home: "4-3", ou_away: "4-3", ou_l5: "3-2", ou_streak: "O3", ou_margin: 3.9, ppg: 22.2, papg: 27.2, diff: -5.0, l5_ppg: 21.8, l5_papg: 29.0, l5_diff: -7.2, l3_diff: -6.0, off_epp: -0.021, def_epp: 0.044, net_epp: -0.065, l5_net_epp: -0.058, net_epa_rk: 24, ypg: 357.6, pass_ypg: 255.1, rush_ypg: 102.5, yds_all: 393.4, pass_all: 259.4, rush_all: 133.9, to_diff: -8, sacks_for: 37, sacks_ag: 42, qb: "Spencer Rattler", log5: ["W11 @ CHI L 13-21 (ATS W, U)", "W12 @ CIN L 9-19 (ATS L, U)", "W13 vs GB L 20-33 (ATS L, O)", "W14 @ CAR L 35-52 (ATS L, O)", "W15 @ TB W 32-20 (ATS W, O)"] },
  NYG: { abbr: "NYG", name: "New York Giants", su: "8-5-1", su_home: "5-3", su_away: "3-2-1", su_div: "2-1-1", su_l5: "3-2", su_streak: "W1", ats: "8-6", ats_w: 8, ats_l: 6, ats_home: "5-3", ats_away: "3-3", ats_fav: "3-2", ats_dog: "5-4", ats_l5: "2-3", ats_streak: "W1", ats_margin: 1.5, ou: "9-5", ou_o: 9, ou_u: 5, ou_home: "5-3", ou_away: "4-2", ou_l5: "3-2", ou_streak: "U1", ou_margin: 2.9, ppg: 22.4, papg: 23.4, diff: -1.0, l5_ppg: 22.2, l5_papg: 26.4, l5_diff: -4.2, l3_diff: -10.0, off_epp: 0.003, def_epp: 0.015, net_epp: -0.013, l5_net_epp: -0.075, net_epa_rk: 20, ypg: 354.6, pass_ypg: 243.9, rush_ypg: 110.7, yds_all: 350.9, pass_all: 227.1, rush_all: 123.7, to_diff: -1, sacks_for: 27, sacks_ag: 41, qb: "J.J. McCarthy", log5: ["W11 vs JAX W 23-18 (ATS W, U)", "W12 @ IND W 34-30 (ATS L, O)", "W13 vs SF L 23-33 (ATS L, O)", "W14 @ SEA L 10-38 (ATS L, O)", "W15 vs CLE W 21-13 (ATS W, U)"] },
  NYJ: { abbr: "NYJ", name: "New York Jets", su: "5-9", su_home: "1-5", su_away: "4-4", su_div: "1-3", su_l5: "3-2", su_streak: "W1", ats: "8-5-1", ats_w: 8, ats_l: 5, ats_home: "3-3", ats_away: "5-2-1", ats_fav: "3-2", ats_dog: "5-3-1", ats_l5: "4-1", ats_streak: "W4", ats_margin: 0.1, ou: "7-7", ou_o: 7, ou_u: 7, ou_home: "3-3", ou_away: "4-4", ou_l5: "3-2", ou_streak: "O2", ou_margin: 1.1, ppg: 21.5, papg: 23.4, diff: -1.9, l5_ppg: 23.8, l5_papg: 21.0, l5_diff: 2.8, l3_diff: 10.0, off_epp: 0.005, def_epp: 0.022, net_epp: -0.016, l5_net_epp: 0.031, net_epa_rk: 21, ypg: 363.6, pass_ypg: 252.8, rush_ypg: 110.9, yds_all: 357.4, pass_all: 234.4, rush_all: 123.1, to_diff: 2, sacks_for: 39, sacks_ag: 38, qb: "Geno Smith", log5: ["W10 vs BUF L 12-31 (ATS L, U)", "W11 @ LAC W 27-24 (ATS W, O)", "W12 @ MIA W 23-12 (ATS W, U)", "W14 vs DEN L 22-24 (ATS W, O)", "W15 @ ARI W 35-14 (ATS W, O)"] },
  PHI: { abbr: "PHI", name: "Philadelphia Eagles", su: "4-10", su_home: "2-6", su_away: "2-4", su_div: "2-3", su_l5: "2-3", su_streak: "L3", ats: "4-10", ats_w: 4, ats_l: 10, ats_home: "2-6", ats_away: "2-4", ats_fav: "0-5", ats_dog: "4-5", ats_l5: "3-2", ats_streak: "W1", ats_margin: -5.5, ou: "7-7", ou_o: 7, ou_u: 7, ou_home: "4-4", ou_away: "3-3", ou_l5: "3-2", ou_streak: "O1", ou_margin: 3.4, ppg: 18.6, papg: 26.1, diff: -7.5, l5_ppg: 22.6, l5_papg: 29.0, l5_diff: -6.4, l3_diff: -12.0, off_epp: -0.082, def_epp: 0.075, net_epp: -0.158, l5_net_epp: -0.137, net_epa_rk: 31, ypg: 309.5, pass_ypg: 217.3, rush_ypg: 92.2, yds_all: 393.1, pass_all: 260.9, rush_all: 132.2, to_diff: -6, sacks_for: 32, sacks_ag: 47, qb: "Joe Milton III", log5: ["W11 vs PIT W 19-16 (ATS W, U)", "W12 @ DAL W 39-38 (ATS W, O)", "W13 @ ARI L 38-39 (ATS L, O)", "W14 vs IND L 0-27 (ATS L, U)", "W15 vs SEA L 17-25 (ATS W, O)"] },
  PIT: { abbr: "PIT", name: "Pittsburgh Steelers", su: "8-5-1", su_home: "6-0-1", su_away: "2-5", su_div: "2-2-1", su_l5: "2-2-1", su_streak: "T1", ats: "8-6", ats_w: 8, ats_l: 6, ats_home: "6-1", ats_away: "2-5", ats_fav: "5-3", ats_dog: "3-3", ats_l5: "2-3", ats_streak: "L2", ats_margin: 1.3, ou: "5-9", ou_o: 5, ou_u: 9, ou_home: "2-5", ou_away: "3-4", ou_l5: "0-5", ou_streak: "U5", ou_margin: -2.1, ppg: 19.7, papg: 18.3, diff: 1.4, l5_ppg: 15.6, l5_papg: 14.8, l5_diff: 0.8, l3_diff: -5.0, off_epp: -0.053, def_epp: -0.049, net_epp: -0.005, l5_net_epp: -0.002, net_epa_rk: 18, ypg: 345.6, pass_ypg: 243.3, rush_ypg: 102.4, yds_all: 333.4, pass_all: 249.7, rush_all: 83.6, to_diff: 7, sacks_for: 37, sacks_ag: 36, qb: "Mason Rudolph", log5: ["W11 @ PHI L 16-19 (ATS L, U)", "W12 vs DEN W 27-5 (ATS W, U)", "W13 vs HOU W 13-10 (ATS W, U)", "W14 @ JAX L 9-27 (ATS L, U)", "W15 vs BAL T 13-13 (ATS L, U)"] },
  SEA: { abbr: "SEA", name: "Seattle Seahawks", su: "9-5", su_home: "6-2", su_away: "3-3", su_div: "2-2", su_l5: "4-1", su_streak: "W3", ats: "6-6-2", ats_w: 6, ats_l: 6, ats_home: "4-2-2", ats_away: "2-4", ats_fav: "6-6-2", ats_dog: "0-0", ats_l5: "3-2", ats_streak: "L1", ats_margin: 2.2, ou: "6-8", ou_o: 6, ou_u: 8, ou_home: "4-4", ou_away: "2-4", ou_l5: "2-3", ou_streak: "O2", ou_margin: -1.8, ppg: 24.2, papg: 16.6, diff: 7.6, l5_ppg: 27.4, l5_papg: 14.0, l5_diff: 13.4, l3_diff: 20.7, off_epp: 0.021, def_epp: -0.074, net_epp: 0.096, l5_net_epp: 0.214, net_epa_rk: 6, ypg: 365.0, pass_ypg: 241.4, rush_ypg: 123.6, yds_all: 289.6, pass_all: 198.5, rush_all: 91.1, to_diff: 0, sacks_for: 40, sacks_ag: 36, qb: "Sam Darnold", log5: ["W10 @ LV W 21-13 (ATS W, U)", "W12 @ SF L 17-20 (ATS L, U)", "W13 vs DAL W 36-10 (ATS W, U)", "W14 vs NYG W 38-10 (ATS W, O)", "W15 @ PHI W 25-17 (ATS L, O)"] },
  SF: { abbr: "SF", name: "San Francisco 49ers", su: "13-1", su_home: "8-0", su_away: "5-1", su_div: "5-0", su_l5: "5-0", su_streak: "W7", ats: "11-3", ats_w: 11, ats_l: 3, ats_home: "6-2", ats_away: "5-1", ats_fav: "8-3", ats_dog: "3-0", ats_l5: "5-0", ats_streak: "W7", ats_margin: 6.1, ou: "8-6", ou_o: 8, ou_u: 6, ou_home: "4-4", ou_away: "4-2", ou_l5: "3-2", ou_streak: "O1", ou_margin: 2.4, ppg: 30.5, papg: 19.9, diff: 10.6, l5_ppg: 29.2, l5_papg: 16.6, l5_diff: 12.6, l3_diff: 11.7, off_epp: 0.186, def_epp: -0.013, net_epp: 0.199, l5_net_epp: 0.199, net_epa_rk: 1, ypg: 408.6, pass_ypg: 272.9, rush_ypg: 135.7, yds_all: 341.5, pass_all: 258.2, rush_all: 83.3, to_diff: 10, sacks_for: 35, sacks_ag: 21, qb: "Brock Purdy", log5: ["W11 vs MIN W 35-10 (ATS W, O)", "W12 vs SEA W 20-17 (ATS W, U)", "W13 @ NYG W 33-23 (ATS W, O)", "W14 vs LAR W 27-12 (ATS W, U)", "W15 @ LAC W 31-21 (ATS W, O)"] },
  TB: { abbr: "TB", name: "Tampa Bay Buccaneers", su: "5-9", su_home: "2-6", su_away: "3-3", su_div: "2-2", su_l5: "2-3", su_streak: "L1", ats: "6-7-1", ats_w: 6, ats_l: 7, ats_home: "2-5-1", ats_away: "4-2", ats_fav: "2-3", ats_dog: "4-4-1", ats_l5: "2-3", ats_streak: "L1", ats_margin: 0.1, ou: "9-5", ou_o: 9, ou_u: 5, ou_home: "4-4", ou_away: "5-1", ou_l5: "4-1", ou_streak: "O2", ou_margin: 1.6, ppg: 22.6, papg: 23.1, diff: -0.5, l5_ppg: 22.8, l5_papg: 29.0, l5_diff: -6.2, l3_diff: -1.0, off_epp: -0.038, def_epp: -0.029, net_epp: -0.009, l5_net_epp: -0.107, net_epa_rk: 19, ypg: 356.2, pass_ypg: 208.6, rush_ypg: 147.6, yds_all: 344.7, pass_all: 250.9, rush_all: 93.9, to_diff: 3, sacks_for: 27, sacks_ag: 46, qb: "Baker Mayfield", log5: ["W11 @ DET L 21-31 (ATS L, O)", "W12 vs CAR L 20-38 (ATS L, O)", "W13 vs LAC W 20-12 (ATS W, U)", "W14 @ BAL W 33-32 (ATS W, O)", "W15 vs NO L 20-32 (ATS L, O)"] },
  TEN: { abbr: "TEN", name: "Tennessee Titans", su: "3-11", su_home: "2-5", su_away: "1-6", su_div: "2-3", su_l5: "2-3", su_streak: "W1", ats: "7-7", ats_w: 7, ats_l: 7, ats_home: "3-4", ats_away: "4-3", ats_fav: "1-1", ats_dog: "6-6", ats_l5: "3-2", ats_streak: "W3", ats_margin: -1.0, ou: "9-5", ou_o: 9, ou_u: 5, ou_home: "4-3", ou_away: "5-2", ou_l5: "4-1", ou_streak: "U1", ou_margin: 4.8, ppg: 20.6, papg: 28.0, diff: -7.4, l5_ppg: 24.2, l5_papg: 30.6, l5_diff: -6.4, l3_diff: 2.0, off_epp: -0.001, def_epp: 0.102, net_epp: -0.103, l5_net_epp: -0.087, net_epa_rk: 28, ypg: 338.6, pass_ypg: 230.5, rush_ypg: 108.1, yds_all: 405.2, pass_all: 283.9, rush_all: 121.3, to_diff: 2, sacks_for: 28, sacks_ag: 31, qb: "Cam Ward", log5: ["W11 @ DAL L 30-51 (ATS L, O)", "W12 @ JAX L 20-37 (ATS L, O)", "W13 vs WSH W 27-20 (ATS W, O)", "W14 @ DET L 24-31 (ATS W, O)", "W15 vs IND W 20-14 (ATS W, U)"] },
  WSH: { abbr: "WSH", name: "Washington Commanders", su: "6-7-1", su_home: "4-3-1", su_away: "2-4", su_div: "2-2-1", su_l5: "3-2", su_streak: "L1", ats: "8-6", ats_w: 8, ats_l: 6, ats_home: "4-4", ats_away: "4-2", ats_fav: "2-3", ats_dog: "6-3", ats_l5: "3-2", ats_streak: "L1", ats_margin: 0.0, ou: "7-7", ou_o: 7, ou_u: 7, ou_home: "2-6", ou_away: "5-1", ou_l5: "2-3", ou_streak: "U2", ou_margin: 0.4, ppg: 22.0, papg: 23.4, diff: -1.4, l5_ppg: 22.4, l5_papg: 21.0, l5_diff: 1.4, l3_diff: -1.7, off_epp: 0.005, def_epp: 0.03, net_epp: -0.024, l5_net_epp: 0.018, net_epa_rk: 23, ypg: 352.6, pass_ypg: 229.3, rush_ypg: 123.3, yds_all: 376.3, pass_all: 275.2, rush_all: 101.1, to_diff: 11, sacks_for: 26, sacks_ag: 33, qb: "Jayden Daniels", log5: ["W11 vs CIN W 22-20 (ATS W, U)", "W12 @ ARI W 27-17 (ATS W, O)", "W13 @ TEN L 20-27 (ATS L, O)", "W14 vs HOU W 22-19 (ATS W, U)", "W15 vs ATL L 21-22 (ATS L, U)"] },
};

function fmtSigned(n: number, digits = 1): string {
  const s = n.toFixed(digits);
  return n > 0 ? `+${s}` : s;
}

function fmtSpread(homeSpread: number, away: string, home: string): string {
  if (homeSpread === 0) return "PK";
  return homeSpread < 0 ? `${home} ${homeSpread}` : `${away} -${homeSpread}`;
}

function buildTrendAngles(g: Game, a: Team, h: Team): string[] {
  const notes: string[] = [];
  if (a.ats_w >= 9) notes.push(`${a.abbr} is ${a.ats} ATS (${fmtSigned(a.ats_margin)} avg cover margin, ${a.ats_away} away).`);
  if (h.ats_w >= 9) notes.push(`${h.abbr} is ${h.ats} ATS (${fmtSigned(h.ats_margin)} avg cover margin, ${h.ats_home} at home).`);
  if (a.ats_l >= 9) notes.push(`${a.abbr} has struggled against the number at ${a.ats} ATS (${fmtSigned(a.ats_margin)} avg margin).`);
  if (h.ats_l >= 9) notes.push(`${h.abbr} is ${h.ats} ATS overall and ${h.ats_home} ATS at home.`);
  if (a.ou_o >= 9 || h.ou_o >= 9) {
    notes.push(`Over profile: ${a.abbr} is ${a.ou} O/U (${a.ou_away} away, ${fmtSigned(a.ou_margin)} vs total) and ${h.abbr} is ${h.ou} O/U (${h.ou_home} at home, ${fmtSigned(h.ou_margin)} vs total).`);
  } else if (a.ou_u >= 8 || h.ou_u >= 8) {
    notes.push(`Under profile: ${a.abbr} is ${a.ou} O/U (${a.ou_l5} L5) and ${h.abbr} is ${h.ou} O/U (${h.ou_l5} L5).`);
  }
  const epaGap = a.net_epp - h.net_epp;
  if (Math.abs(epaGap) >= 0.08) {
    const better = epaGap > 0 ? a : h;
    const worse = epaGap > 0 ? h : a;
    notes.push(`Efficiency gap: ${better.abbr} ranks #${better.net_epa_rk} in net EPA/play (${fmtSigned(better.net_epp, 3)}) vs ${worse.abbr} at #${worse.net_epa_rk} (${fmtSigned(worse.net_epp, 3)}).`);
  }
  if (Math.abs(a.l5_net_epp - a.net_epp) >= 0.06) {
    const dir = a.l5_net_epp > a.net_epp ? "surging" : "fading";
    notes.push(`${a.abbr} form shift: ${dir} over L5 (${fmtSigned(a.l5_net_epp, 3)} net EPA/play vs ${fmtSigned(a.net_epp, 3)} season, L5 diff ${fmtSigned(a.l5_diff)}).`);
  }
  if (Math.abs(h.l5_net_epp - h.net_epp) >= 0.06) {
    const dir = h.l5_net_epp > h.net_epp ? "surging" : "fading";
    notes.push(`${h.abbr} form shift: ${dir} over L5 (${fmtSigned(h.l5_net_epp, 3)} net EPA/play vs ${fmtSigned(h.net_epp, 3)} season, L5 diff ${fmtSigned(h.l5_diff)}).`);
  }
  if (Math.abs(g.away_rest - g.home_rest) >= 3) {
    const rested = g.away_rest > g.home_rest ? `${a.abbr} (${g.away_rest}d vs ${g.home_rest}d)` : `${h.abbr} (${g.home_rest}d vs ${g.away_rest}d)`;
    notes.push(`Rest edge: ${rested}.`);
  }
  if (g.h2h_2026) notes.push(`Earlier 2026 meeting: ${g.h2h_2026}.`);
  if (notes.length === 0) {
    notes.push(`Season net EPA/play: ${a.abbr} #${a.net_epa_rk} (${fmtSigned(a.net_epp, 3)}) vs ${h.abbr} #${h.net_epa_rk} (${fmtSigned(h.net_epp, 3)}).`);
  }
  return notes;
}

export default function App() {
  const [dayFilter, setDayFilter] = useState<string>("All");
  const [search, setSearch] = useState<string>("");
  const [selectedGame, setSelectedGame] = useState<string>("ALL");
  const [barMetric, setBarMetric] = useState<string>("ats");
  const [tableView, setTableView] = useState<string>("ats");
  const [tableSort, setTableSort] = useState<string>("net_epa_rk");

  const allTeams = useMemo(() => Object.values(TEAMS), []);

  const topAtsTeam = useMemo(
    () => [...allTeams].sort((a, b) => (b.ats_w - b.ats_l) - (a.ats_w - a.ats_l) || b.ats_margin - a.ats_margin)[0],
    [allTeams]
  );

  const topOverTeam = useMemo(
    () => [...allTeams].sort((a, b) => (b.ou_o - b.ou_u) - (a.ou_o - a.ou_u) || b.ou_margin - a.ou_margin)[0],
    [allTeams]
  );

  const filteredGames = useMemo(() => {
    const q = search.trim().toLowerCase();
    return GAMES.filter((g) => {
      if (selectedGame !== "ALL" && g.id !== selectedGame) return false;
      if (dayFilter !== "All" && g.day !== dayFilter) return false;
      if (q) {
        const hay = `${g.away} ${g.home} ${g.away_name} ${g.home_name} ${g.venue} ${g.broadcast}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [dayFilter, search, selectedGame]);

  const scatterPoints = useMemo(
    () =>
      allTeams.map((t) => ({
        x: t.off_epp,
        y: -t.def_epp,
        label: t.abbr,
        series: t.ats_w >= 8 ? "8+ ATS Wins" : t.ats_l >= 8 ? "8+ ATS Losses" : "Mid ATS",
      })),
    [allTeams]
  );

  const barItems = useMemo(() => {
    if (barMetric === "ats") {
      return [...allTeams]
        .sort((a, b) => b.ats_margin - a.ats_margin)
        .slice(0, 10)
        .map((t) => ({
          label: `${t.abbr} (${t.ats})`,
          value: Math.max(0.1, Number((t.ats_margin + 6).toFixed(1))),
          display: `${fmtSigned(t.ats_margin)} pts`,
          meta: `SU ${t.su}`,
        }));
    }
    if (barMetric === "over") {
      return [...allTeams]
        .sort((a, b) => b.ou_margin - a.ou_margin)
        .slice(0, 10)
        .map((t) => ({
          label: `${t.abbr} (${t.ou})`,
          value: Math.max(0.1, Number((t.ou_margin + 8).toFixed(1))),
          display: `${fmtSigned(t.ou_margin)} pts`,
          meta: `${t.ppg} PF / ${t.papg} PA`,
        }));
    }
    return [...allTeams]
      .sort((a, b) => b.l5_net_epp - a.l5_net_epp)
      .slice(0, 10)
      .map((t) => ({
        label: `${t.abbr} (${t.su_l5} L5)`,
        value: Math.max(0.01, Number((t.l5_net_epp + 0.3).toFixed(3))),
        display: `${fmtSigned(t.l5_net_epp, 3)} EPA/p`,
        meta: `L5 diff ${fmtSigned(t.l5_diff)}`,
      }));
  }, [allTeams, barMetric]);

  const sortedTeams = useMemo(() => {
    const arr = [...allTeams];
    if (tableSort === "net_epa_rk") arr.sort((a, b) => a.net_epa_rk - b.net_epa_rk);
    else if (tableSort === "ats_w") arr.sort((a, b) => (b.ats_w - b.ats_l) - (a.ats_w - a.ats_l) || b.ats_margin - a.ats_margin);
    else if (tableSort === "ats_margin") arr.sort((a, b) => b.ats_margin - a.ats_margin);
    else if (tableSort === "ou_o") arr.sort((a, b) => (b.ou_o - b.ou_u) - (a.ou_o - a.ou_u) || b.ou_margin - a.ou_margin);
    else if (tableSort === "diff") arr.sort((a, b) => b.diff - a.diff);
    else if (tableSort === "l5_diff") arr.sort((a, b) => b.l5_diff - a.l5_diff);
    return arr;
  }, [allTeams, tableSort]);

  const teamColumns = useMemo(() => {
    if (tableView === "ats") return ["Team", "SU", "ATS", "Home ATS", "Away ATS", "Fav / Dog", "L5 ATS", "Cover Avg"];
    if (tableView === "ou") return ["Team", "O/U", "Home O/U", "Away O/U", "L5 O/U", "vs Total", "PPG / PAPG", "L5 Diff"];
    return ["Team", "EPA Rk", "Off EPA", "Def EPA", "Net EPA", "L5 Net", "YPG / All", "TO Diff"];
  }, [tableView]);

  const teamRows = useMemo(() => {
    return sortedTeams.map((t) => {
      if (tableView === "ats") {
        return [
          `${t.abbr} (${t.su_streak})`,
          t.su,
          { text: t.ats, tone: t.ats_w >= 9 ? ("success" as const) : t.ats_l >= 9 ? ("danger" as const) : undefined },
          t.ats_home,
          t.ats_away,
          `${t.ats_fav} / ${t.ats_dog}`,
          t.ats_l5,
          fmtSigned(t.ats_margin),
        ];
      }
      if (tableView === "ou") {
        return [
          `${t.abbr} (${t.ou_streak})`,
          { text: t.ou, tone: t.ou_o >= 9 ? ("success" as const) : t.ou_u >= 9 ? ("warning" as const) : undefined },
          t.ou_home,
          t.ou_away,
          t.ou_l5,
          fmtSigned(t.ou_margin),
          `${t.ppg} / ${t.papg}`,
          fmtSigned(t.l5_diff),
        ];
      }
      return [
        `${t.abbr} (${t.qb})`,
        `#${t.net_epa_rk}`,
        fmtSigned(t.off_epp, 3),
        fmtSigned(t.def_epp, 3),
        { text: fmtSigned(t.net_epp, 3), tone: t.net_epp >= 0.08 ? ("success" as const) : t.net_epp <= -0.08 ? ("danger" as const) : undefined },
        fmtSigned(t.l5_net_epp, 3),
        `${t.ypg} / ${t.yds_all}`,
        fmtSigned(t.to_diff, 0),
      ];
    });
  }, [sortedTeams, tableView]);

  const dayCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const g of GAMES) counts[g.day] = (counts[g.day] || 0) + 1;
    return counts;
  }, []);

  return (
    <Page
      title="NFL Week 16 Game Cards & 2026 Team Trends"
      summary="All 16 upcoming Week 16 NFL matchups (Dec 24–28, 2026) with live DraftKings lines and full 2026 season trend profiles across all 32 teams through Week 15."
      sources={[
        "Live Week 16 DraftKings lines via ESPN scoreboard API (captured Dec 23, 2026, 11:21 AM PT)",
        "2026 Weeks 1–15 results, closing spreads, and closing totals via nflverse games.csv (224 games cross-checked 0 mismatches vs ESPN)",
        "2026 Weeks 1–15 team EPA, yards, sacks, and turnovers via nflverse stats_team_week_2026.parquet (448 team-games)",
      ]}
      width="wide"
    >
      <Section heading="Slate overview">
        <Text>
          Every Week 16 game card below pairs live DraftKings odds with 14-game 2026 season trends for both teams, covering straight-up splits, against-the-spread records, over/under tendencies, scoring form, EPA per play, yards, turnovers, and last-five game logs.
        </Text>
        <Metrics
          metrics={[
            { value: GAMES.length, label: "Week 16 games", detail: "Thu Dec 24 – Mon Dec 28" },
            { value: 224, label: "2026 games graded", detail: "Weeks 1–15 (14 per team)" },
            { value: `${topAtsTeam.abbr} ${topAtsTeam.ats}`, label: "Best ATS record", detail: `${fmtSigned(topAtsTeam.ats_margin)} avg cover margin`, tone: "success" },
            { value: `${topOverTeam.abbr} ${topOverTeam.ou}`, label: "Top Over team", detail: `${fmtSigned(topOverTeam.ou_margin)} avg vs total` },
          ]}
        />
        <Callout lead="Reference only — not a FINAL CALL" tone="info">
          These cards and 2026 team trends are informational research. NFL spread and totals models remain paper-only until they clear their forward evidence bar, and only DM messages headed FINAL CALL are real bets.
        </Callout>
      </Section>

      <Section heading="Week 16 game cards" caption="Filter by game day, jump to a matchup, or search by team, venue, or broadcast.">
        <Segmented
          value={dayFilter}
          onChange={(v: string) => {
            setDayFilter(v);
            setSelectedGame("ALL");
          }}
          options={[
            { value: "All", label: "All", count: GAMES.length },
            { value: "Thu Dec 24", label: "Thu Dec 24", count: dayCounts["Thu Dec 24"] || 0 },
            { value: "Fri Dec 25", label: "Fri Dec 25", count: dayCounts["Fri Dec 25"] || 0 },
            { value: "Sat Dec 26", label: "Sat Dec 26", count: dayCounts["Sat Dec 26"] || 0 },
            { value: "Sun Dec 27", label: "Sun Dec 27", count: dayCounts["Sun Dec 27"] || 0 },
            { value: "Mon Dec 28", label: "Mon Dec 28", count: dayCounts["Mon Dec 28"] || 0 },
          ]}
        />
        <Grid columns={2} plain>
          <Input
            label="Filter games"
            value={search}
            onChange={(v: string) => setSearch(v)}
            placeholder="Search team (e.g. PIT, Chiefs, Bills, Netflix)..."
          />
          <Select
            label="Jump to matchup"
            value={selectedGame}
            onChange={(v: string) => setSelectedGame(v)}
            options={[
              { value: "ALL", label: "Show all matching games" },
              ...GAMES.map((g) => ({
                value: g.id,
                label: `${g.away} @ ${g.home} — ${g.day} (${g.odds_details}, O/U ${g.total})`,
              })),
            ]}
          />
        </Grid>

        {filteredGames.map((g, idx) => {
          const a = TEAMS[g.away];
          const h = TEAMS[g.home];
          const angles = buildTrendAngles(g, a, h);
          const restLabel = `${a.abbr} ${g.away_rest}d / ${h.abbr} ${g.home_rest}d`;
          return (
            <Section
              key={g.id}
              id={g.id}
              heading={`${idx + 1}. ${g.away_name} (${a.su}) at ${g.home_name} (${h.su})`}
              caption={`${g.kickoff_pt} · ${g.broadcast} · ${g.venue} (${g.roof})${g.div_game ? " · Divisional" : ""}`}
            >
              <Properties
                items={[
                  { label: "DraftKings spread", value: fmtSpread(g.spread_home, g.away, g.home) },
                  { label: "DraftKings total", value: `O/U ${g.total}` },
                  { label: "Starting QBs (W15)", value: `${a.abbr}: ${a.qb} · ${h.abbr}: ${h.qb}` },
                  { label: "Rest days", value: restLabel },
                  ...(g.h2h_2026 ? [{ label: "Earlier 2026 meeting", value: g.h2h_2026 }] : []),
                ]}
              />
              <Table
                columns={["2026 Trend", `${a.abbr} (Away)`, `${h.abbr} (Home)`]}
                align={["start", "end", "end"]}
                rows={[
                  ["SU (Home / Away / Div)", `${a.su} (${a.su_home} H / ${a.su_away} A / ${a.su_div} Div)`, `${h.su} (${h.su_home} H / ${h.su_away} A / ${h.su_div} Div)`],
                  ["ATS overall (Avg margin)", { text: `${a.ats} (${fmtSigned(a.ats_margin)} pts)`, tone: a.ats_w >= 9 ? "success" : a.ats_l >= 9 ? "danger" : undefined }, { text: `${h.ats} (${fmtSigned(h.ats_margin)} pts)`, tone: h.ats_w >= 9 ? "success" : h.ats_l >= 9 ? "danger" : undefined }],
                  ["ATS splits (Site / Fav / Dog)", `${a.ats_away} Away · ${a.ats_fav} Fav · ${a.ats_dog} Dog`, `${h.ats_home} Home · ${h.ats_fav} Fav · ${h.ats_dog} Dog`],
                  ["Last 5 form (SU / ATS / Streak)", `${a.su_l5} SU · ${a.ats_l5} ATS (${a.ats_streak})`, `${h.su_l5} SU · ${h.ats_l5} ATS (${h.ats_streak})`],
                  ["Over / Under (Site / L5 / Avg)", `${a.ou} (${a.ou_away} Away · ${a.ou_l5} L5 · ${fmtSigned(a.ou_margin)})`, `${h.ou} (${h.ou_home} Home · ${h.ou_l5} L5 · ${fmtSigned(h.ou_margin)})`],
                  ["Scoring (PPG / PAPG / Diff)", `${a.ppg} / ${a.papg} (${fmtSigned(a.diff)})`, `${h.ppg} / ${h.papg} (${fmtSigned(h.diff)})`],
                  ["Last 5 Scoring (PPG / PAPG / Diff)", `${a.l5_ppg} / ${a.l5_papg} (${fmtSigned(a.l5_diff)})`, `${h.l5_ppg} / ${h.l5_papg} (${fmtSigned(h.l5_diff)})`],
                  ["Net EPA/play (Season Rk / L5)", `${fmtSigned(a.net_epp, 3)} (#${a.net_epa_rk}) · L5 ${fmtSigned(a.l5_net_epp, 3)}`, `${fmtSigned(h.net_epp, 3)} (#${h.net_epa_rk}) · L5 ${fmtSigned(h.l5_net_epp, 3)}`],
                  ["Off / Def EPA per play", `${fmtSigned(a.off_epp, 3)} Off · ${fmtSigned(a.def_epp, 3)} Def`, `${fmtSigned(h.off_epp, 3)} Off · ${fmtSigned(h.def_epp, 3)} Def`],
                  ["Yards/G (Pass + Rush)", `${a.ypg} (${a.pass_ypg} P / ${a.rush_ypg} R)`, `${h.ypg} (${h.pass_ypg} P / ${h.rush_ypg} R)`],
                  ["Yards Allowed/G (Pass + Rush)", `${a.yds_all} (${a.pass_all} P / ${a.rush_all} R)`, `${h.yds_all} (${h.pass_all} P / ${h.rush_all} R)`],
                  ["Turnovers Diff / Sacks (For-Ag)", `${fmtSigned(a.to_diff, 0)} TO · ${a.sacks_for}-${a.sacks_ag} sacks`, `${fmtSigned(h.to_diff, 0)} TO · ${h.sacks_for}-${h.sacks_ag} sacks`],
                ]}
              />
              <Rows
                rows={[
                  {
                    lead: "Trend notes",
                    title: angles[0],
                    detail: angles.slice(1).join(" "),
                  },
                  {
                    lead: `${a.abbr} L5`,
                    title: a.log5.join(" · "),
                    meta: `SU ${a.su_streak} · ATS ${a.ats_streak} · ${a.ou_streak}`,
                  },
                  {
                    lead: `${h.abbr} L5`,
                    title: h.log5.join(" · "),
                    meta: `SU ${h.su_streak} · ATS ${h.ats_streak} · ${h.ou_streak}`,
                  },
                ]}
              />
            </Section>
          );
        })}
      </Section>

      <Section heading="2026 league-wide efficiency & betting leaders">
        <Segmented
          value={barMetric}
          onChange={(v: string) => setBarMetric(v)}
          options={[
            { value: "ats", label: "Top 10 ATS Cover Margin" },
            { value: "over", label: "Top 10 Over Margin" },
            { value: "l5", label: "Hottest L5 Net EPA" },
          ]}
        />
        <Grid columns={2}>
          <Section heading="Offensive vs defensive EPA per play" caption="Higher y-axis means stronger defense (negative EPA allowed flipped positive).">
            <Scatter
              points={scatterPoints}
              x={{ name: "Offensive EPA/play", format: (v: number) => fmtSigned(v, 2) }}
              y={{ name: "Defensive EPA/play (flipped)", format: (v: number) => fmtSigned(v, 2) }}
            />
          </Section>
          <Section
            heading={
              barMetric === "ats"
                ? "Top 10 ATS cover margin (2026)"
                : barMetric === "over"
                ? "Top 10 Over margin vs closing total (2026)"
                : "Top 10 Last-5 Net EPA per play"
            }
          >
            <Bars bars={barItems} emphasis={0} />
          </Section>
        </Grid>
      </Section>

      <Section heading="All 32 teams — 2026 trend explorer">
        <Grid columns={2} plain>
          <Segmented
            value={tableView}
            onChange={(v: string) => setTableView(v)}
            options={[
              { value: "ats", label: "ATS & Splits" },
              { value: "ou", label: "Totals & Scoring" },
              { value: "epa", label: "EPA & Yards" },
            ]}
          />
          <Select
            label="Sort by"
            value={tableSort}
            onChange={(v: string) => setTableSort(v)}
            options={[
              { value: "net_epa_rk", label: "Net EPA/play rank" },
              { value: "ats_w", label: "ATS record" },
              { value: "ats_margin", label: "ATS cover margin" },
              { value: "ou_o", label: "Over record" },
              { value: "diff", label: "Season point differential" },
              { value: "l5_diff", label: "Last-5 point differential" },
            ]}
          />
        </Grid>
        <Table
          columns={teamColumns}
          rows={teamRows}
          align={["start", "end", "end", "end", "end", "end", "end", "end"]}
        />
      </Section>

      <Floating edge="bottom" align="end">
        <BackToTop />
      </Floating>
    </Page>
  );
}
