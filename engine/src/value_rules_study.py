"""Tasks 34 and 35 (pre-registered in PROJECT.md 2026-12-07): can a value rule make money?

34: our Dixon-Coles model with a 4% edge rule. 35: back a soft price only when it beats a sharp bookmaker's fair
price. Research only: `python -m src.value_rules_study` (downloads this season's football-data files).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .fetch_results import parse_match_dates
from .diversity_study import MAIN_LEAGUES
from .favourites_study import whole_day_bootstrap_mean
from .fresh_price_study import SEED
from .fresh_selection_study import COST
from .leagues import ENGINE_DIR, LEAGUES, get_league, paths
from .prices import load_prices
from .team_names import canonical_team

REPORT_PATH = ENGINE_DIR / "reports" / "value_rules_study.md"
FOOTBALL_DATA = "https://www.football-data.co.uk/mmz4281/2627/{}.csv"
MIN_EDGE, SHARP_EDGE, MIN_P = 0.04, 0.02, 0.25


def fair(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Probabilities with the margin removed proportionally."""
    inverse = 1 / frame[columns].apply(pd.to_numeric, errors="coerce").where(lambda x: x > 1)
    return inverse.div(inverse.sum(axis=1, skipna=False), axis=0)


def model_legs() -> pd.DataFrame:
    legs = pd.concat([pd.read_parquet(paths(code).accumulator_legs) for code in MAIN_LEAGUES], ignore_index=True)
    legs = legs[legs.market.isin(COST)]
    return legs.assign(odds=(1 + legs.market.map(COST)) / legs.bookmaker_probability, p=legs.model_probability,
                       fair=legs.bookmaker_probability)[lambda x: x.odds >= 1.05]


def sharp_legs(matches: pd.DataFrame, soft: str, sharp: str, sharp_goals: str) -> pd.DataFrame:
    """home_win, away_win and over_2.5 legs: soft bookmaker odds against the sharp bookmaker's fair probability."""
    needed = [f"{sharp}H", f"{sharp}D", f"{sharp}A", f"{sharp_goals}>2.5", f"{sharp_goals}<2.5", f"{soft}H", f"{soft}A", f"{soft}>2.5"]
    matches = matches.reindex(columns=[*matches.columns, *[c for c in needed if c not in matches]])
    result, goals = fair(matches, needed[:3]), fair(matches, needed[3:5])
    total = matches.FTHG + matches.FTAG
    base = matches[["league", "date", "home", "away"]]
    parts = [base.assign(market="home_win", p=result.iloc[:, 0], odds=matches[f"{soft}H"], won=matches.FTHG > matches.FTAG),
             base.assign(market="away_win", p=result.iloc[:, 2], odds=matches[f"{soft}A"], won=matches.FTHG < matches.FTAG),
             base.assign(market="over_2.5", p=goals.iloc[:, 0], odds=matches[f"{soft}>2.5"], won=total > 2.5)]
    legs = pd.concat(parts, ignore_index=True)
    return legs.assign(odds=pd.to_numeric(legs.odds, errors="coerce")).dropna(subset=["p", "odds"])


def value(legs: pd.DataFrame) -> pd.DataFrame:
    return legs[(legs.p * legs.odds - 1 >= SHARP_EDGE) & (legs.p >= MIN_P)].reset_index(drop=True)


def read_season(source, code: str) -> pd.DataFrame:
    frame = pd.read_csv(source, encoding="latin-1", on_bad_lines="skip").dropna(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"])
    return frame.assign(league=code, date=parse_match_dates(frame.Date), home=frame.HomeTeam, away=frame.AwayTeam)


def live_legs(season: pd.DataFrame) -> pd.DataFrame:
    """First and last logged Betpawa price of each 2026/27 match against the Betfair Exchange pre-match price."""
    season = season.assign(home=[canonical_team(t, get_league(c)) for t, c in zip(season.HomeTeam, season.league)],
                           away=[canonical_team(t, get_league(c)) for t, c in zip(season.AwayTeam, season.league)])
    exchange = sharp_legs(season.assign(**{"XH": 2.0, "XA": 2.0, "X>2.5": 2.0}), "X", "BFE", "BFE").drop(columns="odds")
    prices = load_prices()
    prices = prices[(prices.snapshot_utc < prices.kickoff_utc) & (prices.betpawa_odds > 1)].sort_values("snapshot_utc")
    grouped = prices.groupby(["league", "home", "away", "market"]).agg(odds=("betpawa_odds", "first"), last=("betpawa_odds", "last"),
                                                                      first_seen=("snapshot_utc", "first"), last_seen=("snapshot_utc", "last"))
    legs = exchange.merge(grouped.reset_index(), on=["league", "home", "away", "market"])
    return legs.assign(clv=legs.odds / legs["last"] - 1)


def row(name: str, bets: pd.DataFrame) -> str:
    if bets.empty:
        return f"| {name} | 0 | | | | |"
    r = whole_day_bootstrap_mean(bets.date, bets.won * bets.odds - 1, seed=SEED)
    return (f"| {name} | {len(bets):,} | {bets.p.mean():.1%} | {bets.won.mean():.1%} | {(bets.p * bets.odds - 1).mean():+.1%} | "
            f"{r[0]:+.1%} ({r[1]:+.1%} to {r[2]:+.1%}) |")


def main() -> None:
    head = ["| Rule | Bets | Said | Won | Promised return | Actual return (95% CI) |", "|---|---:|---:|---:|---:|---:|"]
    model = model_legs()
    lines = ["# Value rules (tasks 34 and 35)", "", "## Task 34: Dixon-Coles + edge rule", "", *head, row("all legs", model)]
    for edge in (0.02, MIN_EDGE, 0.06, 0.08, 0.10):
        lines.append(row(f"edge >= {edge:.0%}" + (" (rule)" if edge == MIN_EDGE else ""), model[model.p - 1 / model.odds >= edge].reset_index(drop=True)))

    folder = ENGINE_DIR / "data" / "raw" / "football_data"
    seasons = {y: pd.concat([read_season(folder / f"{get_league(c).football_data_code}_{y}{y + 1}.csv", c) for c in LEAGUES], ignore_index=True)
               for y in range(19, 26)}
    current = pd.concat([read_season(FOOTBALL_DATA.format(get_league(c).football_data_code), c) for c in LEAGUES], ignore_index=True)
    lines += ["", "## Task 35 H: Bet365 price against a sharp price, same collection time", "", *head]
    pinnacle = pd.concat([sharp_legs(m, "B365", "PS", "P").assign(season=y) for y, m in seasons.items()], ignore_index=True)
    lines += [row("all legs vs Pinnacle", pinnacle), row("**value vs Pinnacle (rule)**", value(pinnacle))]
    lines += [row(f"20{y}/{y + 1} vs Pinnacle", value(pinnacle[pinnacle.season == y])) for y in seasons]
    exchange = pd.concat([sharp_legs(m, "B365", "BFE", "BFE") for m in (seasons[24], seasons[25], current)], ignore_index=True)
    lines.append(row("value vs Betfair Exchange, 2024/25+", value(exchange)))

    live = live_legs(current)
    bets = value(live)
    lines += ["", "## Task 35 L: Betpawa's first logged price against Betfair Exchange, 2026/27", "", *head, row("all legs", live), row("**value (rule)**", bets), ""]
    for name, g in (("all legs", live), ("value", bets)):
        if len(g):
            c = whole_day_bootstrap_mean(g.date, g.clv, seed=SEED)
            lines.append(f"- CLV, {name} ({len(g)}): {c[0]:+.2%} ({c[1]:+.2%} to {c[2]:+.2%})")
    lines.append(f"- {live[['home', 'away']].drop_duplicates().shape[0]} matches; median hours between first and last price "
                 f"{(live.last_seen - live.first_seen).dt.total_seconds().median() / 3600:.0f}")
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
