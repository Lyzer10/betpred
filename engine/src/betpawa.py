"""Real Betpawa Tanzania prices for the markets the model covers.

Betpawa's robots.txt allows crawling of public pages; odds are public. We make a
plain, identified request (no browser disguise) for the Premier League event list,
then one request per match, pausing between requests.

Market ids and encodings were read from the site's own public API:
  3743      1X2 - FT                    1 / X / 2
  28000810  1X2 1UP - FT                1 = home 1Up, 2 = away 1Up
  28000224  Goal (row line 1 = goal 1)  1 / 2 = team to score first
  3795      Both Teams To Score - FT    Yes / No
  5000      Total Score Over/Under - FT row line = goal line
  4693      Double Chance - FT          1X / X2 / 12
Since 14 Dec 2026 a row's line is `specifier` ({"total": "2.5"}, {"number": "1"}); before that it was
`handicap` = line x 4. `row_line` reads both.
"""
from __future__ import annotations

import json
import time

import pandas as pd
import requests

from .leagues import get_league
from .team_names import canonical_team
from .new_league_config import NEW_LEAGUES

BASE_URL = "https://www.betpawa.co.tz/api/sportsbook/v4"
PREMIER_LEAGUE_ID = "11965"
HEADERS = {
    "x-pawa-brand": "betpawa-tanzania", "x-pawa-language": "en", "accept": "application/json",
    "User-Agent": "PL-Predictor/1.0 (personal odds research)",
}
PAUSE_SECONDS = 1.0
RESEARCH_MARKETS = (
    "home_over_0.5", "home_over_1.5", "away_over_0.5", "away_over_1.5", "dnb_home", "dnb_away",
    "fh_over_0.5", "fh_over_1.5", "sh_over_0.5", "sh_over_1.5",
    "dc1up_1x", "dc1up_x2", "dc1up_12", "home_2up", "away_2up",
    "home_win_either_half", "away_win_either_half",
    "interval_10_home", "interval_10_draw", "interval_10_away",
    "first_goal_home", "first_goal_away",
    "home_score_both_halves", "away_score_both_halves",
    "home_win_both_halves", "away_win_both_halves",
    "home_fh_over_0.5", "away_fh_over_0.5", "home_sh_over_0.5", "away_sh_over_0.5",
)


def row_line(row: dict) -> float | None:
    """The goal line (or goal number) of a market row; None when the row has none or it is unreadable."""
    specifier = row.get("specifier") or {}
    try:
        for name in ("total", "number"):
            if specifier.get(name) is not None:
                return float(specifier[name])
        return None if row.get("handicap") is None else float(row["handicap"]) / 4
    except (TypeError, ValueError):
        print(f"Betpawa row with an unreadable line ({specifier or row.get('handicap')}); skipped")
        return None


def parse_markets(markets: list[dict]) -> dict[str, float]:
    """Map Betpawa markets onto the model's market keys; skip suspended or empty prices."""
    return parse_market_prices(markets)[0]


def parse_market_prices(markets: list[dict]) -> tuple[dict[str, float], dict[str, str]]:
    """(market key -> decimal odds, market key -> Betpawa price id); the id builds booking codes."""
    odds: dict[str, float] = {}
    price_ids: dict[str, str] = {}

    def take(key: str, price: dict) -> None:
        if price.get("odds", 0) > 1 and not price.get("suspended", False):
            odds[key] = float(price["odds"])
            if price.get("id") is not None:
                price_ids[key] = str(price["id"])

    for market in markets:
        type_id = market["marketType"]["id"]
        for row in market.get("row", []):
            prices = {p["name"]: p for p in row.get("prices", [])}
            line = row_line(row)
            if type_id == "3743":
                for name, key in (("1", "home_win"), ("X", "draw"), ("2", "away_win")):
                    if name in prices:
                        take(key, prices[name])
            elif type_id == "28000810":
                for name, key in (("1", "home_1up"), ("2", "away_1up")):
                    if name in prices:
                        take(key, prices[name])
            elif type_id == "28000224" and line == 1:
                for name, key in (("1", "home_first"), ("2", "away_first"),
                                  ("1", "first_goal_home"), ("2", "first_goal_away")):
                    if name in prices:
                        take(key, prices[name])
            elif type_id == "4693":
                for name, key in (("1X", "double_1x"), ("X2", "double_x2"), ("12", "double_12")):
                    if name in prices:
                        take(key, prices[name])
            elif type_id == "3795":
                for name, key in (("Yes", "btts_yes"), ("No", "btts_no")):
                    if name in prices:
                        take(key, prices[name])
            elif type_id == "4703":
                for name, key in (("1", "dnb_home"), ("2", "dnb_away")):
                    if name in prices:
                        take(key, prices[name])
            elif type_id == "80000":
                for name, key in (("1X", "dc1up_1x"), ("X2", "dc1up_x2"), ("12", "dc1up_12")):
                    if name in prices:
                        take(key, prices[name])
            elif type_id == "28000850":
                for name, key in (("1", "home_2up"), ("2", "away_2up")):
                    if name in prices:
                        take(key, prices[name])
            elif type_id in ("1096806", "1096809", "1096807", "1096814", "1096805", "1096808"):
                if "Yes" in prices:
                    yes_key = {
                        "1096806": "home_win_either_half",
                        "1096809": "away_win_either_half",
                        "1096807": "home_score_both_halves",
                        "1096814": "away_score_both_halves",
                        "1096805": "home_win_both_halves",
                        "1096808": "away_win_both_halves",
                    }[type_id]
                    take(yes_key, prices["Yes"])
            elif type_id == "28000173" or (type_id == "92000" and row.get("specifier") == {"from": "1", "to": "10"}):
                for name, key in (("1", "interval_10_home"), ("X", "interval_10_draw"), ("2", "interval_10_away")):
                    if name in prices:
                        take(key, prices[name])
            elif type_id in ("4964", "4961", "4982", "4979"):
                if line == 0.5 and "Over" in prices:
                    prefix = {
                        "4964": "home_fh",
                        "4961": "away_fh",
                        "4982": "home_sh",
                        "4979": "away_sh",
                    }[type_id]
                    take(f"{prefix}_over_0.5", prices["Over"])
            elif type_id in ("5006", "5003", "4958", "4976"):
                if line in (0.5, 1.5) and "Over" in prices:
                    prefix = {"5006": "home", "5003": "away", "4958": "fh", "4976": "sh"}[type_id]
                    take(f"{prefix}_over_{line}", prices["Over"])
            elif type_id == "5000":
                if line in (0.5, 1.5, 2.5, 3.5):
                    if "Over" in prices:
                        take(f"over_{line}", prices["Over"])
                    if "Under" in prices and line in (2.5, 3.5):
                        take(f"under_{line}", prices["Under"])
    return odds, price_ids


def fetch_premier_league_odds(session: requests.Session | None = None) -> pd.DataFrame:
    return fetch_competition_odds("EPL", session)


def fetch_competition_odds(league="EPL", session: requests.Session | None = None) -> pd.DataFrame:
    """One row per (match, market) with Betpawa's current decimal odds."""
    session = session or requests.Session()
    query = {"queries": [{"query": {"eventType": "UPCOMING", "categories": ["2"],
                                    "zones": {"competitions": [str(get_league(league).betpawa_competition_id)]}}, "take": 50}]}
    response = session.get(f"{BASE_URL}/events/lists/by-queries", params={"q": json.dumps(query)},
                           headers=HEADERS, timeout=30)
    response.raise_for_status()
    events = response.json()["responses"][0]["responses"]
    rows = []
    for event in events:
        time.sleep(PAUSE_SECONDS)
        detail = session.get(f"{BASE_URL}/events/{event['id']}", headers=HEADERS, timeout=30)
        if not detail.ok:
            continue
        participants = sorted(event["participants"], key=lambda p: p["position"])
        try:
            home, away = (canonical_team(p["name"], league) for p in participants[:2])
        except ValueError as error:
            if get_league(league).code not in NEW_LEAGUES:
                raise
            print(f"{get_league(league).code}: Betpawa event {event['id']} skipped ({error})")
            continue
        kickoff = pd.Timestamp(event["startTime"]).tz_convert("UTC").tz_localize(None)
        odds, price_ids = parse_market_prices(detail.json().get("markets", []))
        for market, price in odds.items():
            rows.append({"home_team": home, "away_team": away, "kickoff_utc": kickoff,
                         "market": market, "betpawa_odds": price, "betpawa_event_id": event["id"],
                         "betpawa_price_id": price_ids.get(market)})
    return pd.DataFrame(rows, columns=["home_team", "away_team", "kickoff_utc", "market", "betpawa_odds",
                                       "betpawa_event_id", "betpawa_price_id"])
