"""Value watch (task 35): Betpawa prices that beat Betfair Exchange's fair price. Tracked on paper, never in slips.

Each match is judged once, at the first run that has both prices (football-data's fixtures.csv carries the exchange
price), exactly as in the study. Real use needs 300 settled bets with a return clearly above zero.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .leagues import LEAGUES, get_league
from .team_names import canonical_team

MIN_EDGE, MIN_P, TARGET = 0.02, 0.25, 300
BOOK_SUM = (0.98, 1.05)          # outside this the exchange price is thin or broken
HOURS_AHEAD = 48


def exchange_fair(row: dict) -> dict[str, float]:
    """Fair home, away and over 2.5 chances from one fixtures.csv row; unusable prices are left out."""
    fair = {}
    for columns, markets in ((("BFEH", "BFED", "BFEA"), ("home_win", None, "away_win")), (("BFE>2.5", "BFE<2.5"), ("over_2.5", None))):
        odds = np.array([pd.to_numeric(row.get(c), errors="coerce") for c in columns], dtype=float)
        if not (odds > 1).all() or not BOOK_SUM[0] <= (1 / odds).sum() <= BOOK_SUM[1]:
            continue
        fair |= {m: float(p) for m, p in zip(markets, 1 / odds / (1 / odds).sum()) if m}
    return fair


def find_bets(legs: pd.DataFrame, fixtures: pd.DataFrame, seen: set[str], now: pd.Timestamp) -> tuple[list[dict], set[str]]:
    """(new value bets, matches judged in this run)."""
    codes = {get_league(c).football_data_code: c for c in LEAGUES}
    fair = {}
    for row in fixtures[fixtures.Div.isin(codes)].to_dict("records"):
        try:
            code = codes[row["Div"]]
            fair[(code, canonical_team(row["HomeTeam"], get_league(code)), canonical_team(row["AwayTeam"], get_league(code)))] = exchange_fair(row)
        except ValueError:
            continue
    soon = legs[(legs.kickoff_utc > now) & (legs.kickoff_utc <= now + pd.Timedelta(hours=HOURS_AHEAD)) & legs.betpawa_odds.notna()]
    bets, judged = [], set()
    for (code, home, away, kickoff), group in soon.groupby(["league", "home_team", "away_team", "kickoff_utc"]):
        key, chances = f"{kickoff:%Y-%m-%d}|{home}|{away}", fair.get((code, home, away))
        if key in seen or not chances:
            continue
        judged.add(key)
        for leg in group.itertuples():
            p = chances.get(leg.market)
            if p is not None and p >= MIN_P and p * leg.betpawa_odds - 1 >= MIN_EDGE:
                bets.append({"league": code, "home": home, "away": away, "kickoff_utc": kickoff.isoformat() + "Z", "market": leg.market,
                             "fair_probability": round(p, 4), "odds": round(float(leg.betpawa_odds), 2), "won": None, "last_odds": None})
    return bets, judged


def update(path: Path, legs: pd.DataFrame | None, fixtures: pd.DataFrame | None, prices: pd.DataFrame, settled: list[dict], now: pd.Timestamp) -> dict:
    """Add new bets, fill results and the last Betpawa price, save, and return the summary for the app."""
    stored = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"seen": [], "bets": []}
    if legs is not None and fixtures is not None:
        bets, judged = find_bets(legs, fixtures, set(stored["seen"]), now)
        stored["bets"] += bets
        stored["seen"] = sorted(set(stored["seen"]) | judged)
    results = {(f["kickoff_utc"][:10], f["home"], f["away"]): f["result"]["outcomes"] for f in settled}
    before = prices[prices.snapshot_utc < prices.kickoff_utc].sort_values("snapshot_utc")
    last = before.groupby(["home", "away", "kickoff_utc", "market"]).betpawa_odds.last()
    for bet in stored["bets"]:
        kickoff = pd.Timestamp(bet["kickoff_utc"]).tz_localize(None)
        if bet["won"] is None:
            bet["won"] = results.get((bet["kickoff_utc"][:10], bet["home"], bet["away"]), {}).get(bet["market"])
        if kickoff <= now and bet["last_odds"] is None:
            price = last.get((bet["home"], bet["away"], kickoff, bet["market"]))
            bet["last_odds"] = None if price is None else round(float(price), 2)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stored, indent=1), encoding="utf-8")
    done = [b for b in stored["bets"] if b["won"] is not None]
    moves = [b["odds"] / b["last_odds"] - 1 for b in stored["bets"] if b["last_odds"]]
    return {"target": TARGET, "found": len(stored["bets"]), "settled": len(done), "won": sum(b["won"] for b in done),
            "roi": round(float(np.mean([b["won"] * b["odds"] - 1 for b in done])), 4) if done else None,
            "clv": round(float(np.mean(moves)), 4) if moves else None,
            "open": [b for b in stored["bets"] if pd.Timestamp(b["kickoff_utc"]).tz_localize(None) > now]}
