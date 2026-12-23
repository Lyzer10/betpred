"""Stage 5: live predictions for upcoming Premier League fixtures.

Runs the same pipeline as the backtests, fitted on everything known today:
  refresh data -> Dixon-Coles blend -> Platt calibration -> goal-timing markets
  -> logit blend with the bookmaker market -> accumulator slips per tier.
Writes web/public/data/predictions.json for the app and keeps a settled history
of every published slip in data/live/slip_history.json.

Usage:  python -m src.predict            (refresh current season, then predict)
        python -m src.predict --no-refresh
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
from datetime import datetime, timezone
from io import StringIO

import numpy as np
import pandas as pd
import requests

from .accumulators import (
    bookmaker_implied,
    LEG_MARKETS, LEGS_PATH, RETAIL_MARGIN, SLIP_MARKETS, TIERS, Tier, best_slip, betting_round, blend,
    bookmaker_fair_probabilities, fit_model_weight,
)
from .backtest import _promoted_initialization
from .booking_codes import add_booking_codes
from .betpawa import fetch_competition_odds
from .health import health_check, pair_monitor, slip_leg_monitor
from .build_dataset import build, understat_results
from .calibration import (
    DC_PATH, ENGINE_DIR, MARKETS, MATCHES_PATH, add_actuals, enforce_probability_constraints, fit_calibrator,
)
from .dixon_coles import fit_dixon_coles, score_matrix, training_window
from .fetch_results import current_season_start, parse_match_dates, season_label
from .goal_timing import (
    GOALS_PATH, TIMING_MARKETS, TIMING_PATH, estimate_time_profile, fit_state_multipliers, simulate_match,
)
from .leagues import get_league, paths
from .market_gates import GATES_PATH
from .prices import clv_report, load_prices, log_prices, log_research_prices
from .market_live import LIVE_LEAGUES, calibrate, league_rho, load_calibrators
from .team_names import canonical_team
from .new_league_config import NEW_LEAGUES
from .football_only import load_history, espn_results, latest_scores, score_actuals

FIXTURES_URL = "https://football-data.co.uk/fixtures.csv"
TUNING_PATH = ENGINE_DIR / "reports" / "stage2_tuning.csv"
LIVE_DIR = ENGINE_DIR / "data" / "live"
HISTORY_PATH = LIVE_DIR / "slip_history.json"
PAUSED_PATH = LIVE_DIR / "paused_pairs.json"     # league x bet types the monitor keeps out of slips
WEB_DATA_PATH = ENGINE_DIR.parent / "web" / "public" / "data" / "predictions.json"
ARCHIVE_DIR = WEB_DATA_PATH.parent / "archive"
SIMULATIONS = 20_000
# A bet is "value" when probability x odds - 1 >= VALUE_EDGE. Keep in sync with web/src/lib.ts.
VALUE_EDGE = 0.03
# Long shots carry the most model error and variance; value singles need at least this probability.
VALUE_MIN_PROBABILITY = 0.25
# If Betpawa pays this much more than the (older) market-average price implies, the
# "edge" is more likely stale information (team news, line move) than a gift: warn and halve the stake.
PRICE_MOVE_WARNING = 0.08
# Bets are grouped by the user's calendar day (Tanzania, EAT), not by UK date.
LOCAL_TZ = "Africa/Dar_es_Salaam"

MARKET_LABELS = {
    "home_win": "Home win", "draw": "Draw", "away_win": "Away win",
    "over_0.5": "Over 0.5 goals", "over_1.5": "Over 1.5 goals", "over_2.5": "Over 2.5 goals",
    "over_3.5": "Over 3.5 goals", "under_2.5": "Under 2.5 goals", "under_3.5": "Under 3.5 goals",
    "btts_yes": "Both teams score", "btts_no": "Both teams score: No",
    "home_1up": "Home 1Up", "away_1up": "Away 1Up",
    "home_first": "Home scores first", "away_first": "Away scores first",
    "double_1x": "Home or draw", "double_x2": "Away or draw", "double_12": "Home or away",
}


_FIXTURES_CSV: pd.DataFrame | None = None


def research_online(no_refresh: bool) -> bool:
    """Research collection needs ESPN, Betpawa and football-data, never Understat. A plain --no-refresh run
    (tests, local) stays offline; the workflow's fallback after an Understat outage sets RESEARCH_ONLINE=1."""
    return not no_refresh or os.environ.get("RESEARCH_ONLINE") == "1"


def _fixtures_csv() -> pd.DataFrame:
    """football-data.co.uk upcoming fixtures for every league, downloaded once per run."""
    global _FIXTURES_CSV
    if _FIXTURES_CSV is None:
        response = requests.get(FIXTURES_URL, timeout=30)
        response.raise_for_status()
        _FIXTURES_CSV = pd.read_csv(StringIO(response.content.decode("utf-8-sig")))
    return _FIXTURES_CSV


def load_fixtures(today: pd.Timestamp, played: pd.DataFrame, league="EPL") -> pd.DataFrame:
    """Upcoming fixtures of one league with average bookmaker odds."""
    selected = get_league(league)
    raw = _fixtures_csv()
    raw = raw[raw.Div == selected.football_data_code].copy()
    if selected.code in NEW_LEAGUES:
        keep = []
        for index, match in raw.iterrows():
            try:
                canonical_team(match.HomeTeam, selected)
                canonical_team(match.AwayTeam, selected)
                keep.append(index)
            except ValueError as error:
                print(f"{selected.code}: fixture skipped ({error})")
        raw = raw.loc[keep]
    fixtures = pd.DataFrame({
        "date": parse_match_dates(raw.Date),
        "time": raw.Time.astype(str),
        "home_team": raw.HomeTeam.map(lambda name: canonical_team(name, selected)),
        "away_team": raw.AwayTeam.map(lambda name: canonical_team(name, selected)),
        # Average market odds; fixtures.csv carries no Pinnacle columns.
        "odds_home": raw.get("AvgH", raw.get("B365H")), "odds_draw": raw.get("AvgD", raw.get("B365D")),
        "odds_away": raw.get("AvgA", raw.get("B365A")),
        "odds_over25": raw.get("Avg>2.5", raw.get("B365>2.5")),
        "odds_under25": raw.get("Avg<2.5", raw.get("B365<2.5")),
    })
    # fixtures.csv times are UK local time.
    local = pd.to_datetime(fixtures.date.dt.strftime("%Y-%m-%d") + " " + fixtures.time, errors="coerce")
    fixtures["kickoff_utc"] = (local.dt.tz_localize("Europe/London", ambiguous="NaT", nonexistent="shift_forward")
                               .dt.tz_convert("UTC").dt.tz_localize(None))
    fixtures["kickoff_utc"] = fixtures.kickoff_utc.fillna(fixtures.date)
    fixtures = fixtures[fixtures.kickoff_utc > today]
    season = season_label(current_season_start(today.date()))
    done = set(zip(played.loc[played.season == season, "home_team"], played.loc[played.season == season, "away_team"]))
    # A boolean array, not a list: an empty list would select no COLUMNS (crash once every match has kicked off).
    fixtures = fixtures[np.array([(h, a) not in done for h, a in zip(fixtures.home_team, fixtures.away_team)], dtype=bool)]
    fixtures["season"] = season
    fixtures["league"] = selected.code
    return fixtures.sort_values(["date", "time"]).reset_index(drop=True)


FALLBACK_HOURS = 48
FALLBACK_MARKETS = {"home_win": "odds_home", "draw": "odds_draw", "away_win": "odds_away",
                    "over_2.5": "odds_over25", "under_2.5": "odds_under25"}
_BETPAWA: dict[str, pd.DataFrame] = {}


def betpawa_prices(code: str) -> pd.DataFrame:
    """Betpawa's current prices for one league, fetched once per run (empty if Betpawa is unavailable)."""
    if code not in _BETPAWA:
        try:
            _BETPAWA[code] = fetch_competition_odds(code)
        except Exception as error:      # Betpawa down or changed: predictions still publish without it
            print(f"Betpawa odds unavailable for {get_league(code).name} ({error})")
            _BETPAWA[code] = pd.DataFrame(columns=["home_team", "away_team", "market", "kickoff_utc", "betpawa_odds"])
    return _BETPAWA[code]


def add_betpawa_fixtures(fixtures: pd.DataFrame, prices: pd.DataFrame, now: pd.Timestamp, played: pd.DataFrame,
                         league: str) -> pd.DataFrame:
    """Fallback when football-data has not posted a match yet (e.g. a midweek round): matches Betpawa prices
    with all five inputs (1X2 and over/under 2.5) and starting within FALLBACK_HOURS are added with Betpawa's
    prices in place of the bookmaker average; the method after that is unchanged. Checked 27 Oct 2026 on 28
    matches with both sources: no bias (mean +0.04 points), typical difference 1.9 points, log loss 0.5577
    (Betpawa) vs 0.5621 (average). Marked `odds_source = "betpawa"`."""
    fixtures = fixtures.assign(odds_source="average")
    if prices.empty:
        return fixtures
    wanted = prices[prices.market.isin(FALLBACK_MARKETS) & (prices.kickoff_utc > now)
                    & (prices.kickoff_utc <= now + pd.Timedelta(hours=FALLBACK_HOURS))]
    table = wanted.pivot_table(index=["home_team", "away_team", "kickoff_utc"], columns="market",
                               values="betpawa_odds", aggfunc="last").reindex(columns=list(FALLBACK_MARKETS)).dropna()
    season = season_label(current_season_start(now.date()))
    have = set(zip(fixtures.home_team, fixtures.away_team))
    done = set(zip(played.loc[played.season == season, "home_team"], played.loc[played.season == season, "away_team"]))
    rows = []
    for (home, away, kickoff), odds in table.iterrows():
        if (home, away) in have or (home, away) in done:
            continue
        local = pd.Timestamp(kickoff).tz_localize("UTC").tz_convert("Europe/London")
        rows.append({"date": local.normalize().tz_localize(None), "time": local.strftime("%H:%M"), "home_team": home,
                     "away_team": away, **{column: float(odds[market]) for market, column in FALLBACK_MARKETS.items()},
                     "kickoff_utc": pd.Timestamp(kickoff), "season": season, "league": league, "odds_source": "betpawa"})
    if not rows:
        return fixtures
    print(f"{get_league(league).name}: {len(rows)} match(es) not yet in football-data, priced from Betpawa")
    return pd.concat([fixtures, pd.DataFrame(rows)], ignore_index=True).sort_values(["date", "time"]).reset_index(drop=True)


def chosen_dc_settings() -> tuple[float, float]:
    tuning = pd.read_csv(TUNING_PATH)
    best = tuning[tuning.variant == "blend"].sort_values("validation_log_loss").iloc[0]
    return float(best.xi), float(best.blend_weight)


def fit_live_model(matches: pd.DataFrame, fixtures: pd.DataFrame, today: pd.Timestamp):
    xi, blend_weight = chosen_dc_settings()
    training = training_window(matches, today)
    teams = sorted(set(fixtures.home_team) | set(fixtures.away_team))
    base = fit_dixon_coles(training, today, xi=xi, variant="blend", blend_weight=blend_weight,
                           prediction_teams=teams)
    promoted = _promoted_initialization(matches, fixtures, training, base)
    model = fit_dixon_coles(training, today, xi=xi, variant="blend", blend_weight=blend_weight,
                            warm_start=base, prediction_teams=teams, promoted_values=promoted)
    return model, {"xi": xi, "blend_weight": blend_weight, "training_matches": len(training),
                   "training_last_date": training.date.max().date().isoformat()}


def fit_calibrators(matches: pd.DataFrame) -> tuple[dict, dict]:
    """Platt calibrators on every settled out-of-sample prediction we have."""
    dc = pd.read_parquet(DC_PATH)
    dc = add_actuals(dc[dc.variant == "blend"].merge(matches, on=["match_id", "date"]))
    main = {market: fit_calibrator(dc[raw], dc[actual], "platt") for market, (raw, actual) in MARKETS.items()}
    timing = pd.read_parquet(TIMING_PATH)
    path = {market: fit_calibrator(timing[raw], timing[actual], "platt")
            for market, (raw, actual) in TIMING_MARKETS.items()}
    return main, path


def predict_fixtures(fixtures, model, matches, goals, calibrators, model_weight) -> pd.DataFrame:
    main_cal, timing_cal = calibrators
    dc_history = pd.read_parquet(DC_PATH)
    dc_history = dc_history[dc_history.variant == "blend"]
    _, profile = estimate_time_profile(goals)
    history_matches = matches[matches.match_id.isin(dc_history.match_id)]
    multipliers = fit_state_multipliers(history_matches, goals[goals.match_id.isin(history_matches.match_id)],
                                        dc_history, profile)
    rows = []
    for index, fixture in fixtures.iterrows():
        matrix, raw = model.predict(fixture.home_team, fixture.away_team)
        cal = pd.DataFrame([{f"cal_{market}": main_cal[market].predict([raw[column]])[0]
                             for market, (column, _) in MARKETS.items()}])
        enforce_probability_constraints(cal, "cal")
        cal = cal.iloc[0]
        timing = simulate_match(raw["lambda_home"], raw["lambda_away"], profile, multipliers,
                                simulations=SIMULATIONS, seed=index + 1, matrix=matrix)
        model_probs = {
            "home_win": cal.cal_home, "draw": cal.cal_draw, "away_win": cal.cal_away,
            "over_0.5": cal.cal_over05, "over_1.5": cal.cal_over15, "over_2.5": cal.cal_over25,
            "over_3.5": cal.cal_over35, "under_2.5": 1 - cal.cal_over25, "under_3.5": 1 - cal.cal_over35,
            "btts_yes": cal.cal_btts, "btts_no": 1 - cal.cal_btts,
            "double_1x": cal.cal_home + cal.cal_draw, "double_x2": cal.cal_draw + cal.cal_away,
            "double_12": cal.cal_home + cal.cal_away,
            **{market: float(timing_cal[market].predict([timing[f"sim_{market}"]])[0])
               for market in ("home_1up", "away_1up", "home_first", "away_first")},
        }
        has_odds = fixture[["odds_home", "odds_draw", "odds_away", "odds_over25", "odds_under25"]].notna().all()
        market_probs = (bookmaker_fair_probabilities(fixture.odds_home, fixture.odds_draw, fixture.odds_away,
                                                     fixture.odds_over25, fixture.odds_under25, model.rho)
                        if has_odds else {})
        for market in LEG_MARKETS:
            model_p = float(model_probs[market])
            market_p = market_probs.get(market)
            final = float(blend(model_p, market_p, model_weight)) if market_p is not None else model_p
            rows.append({
                "fixture": index, "date": fixture.date, "time": fixture.time, "season": fixture.season,
                "kickoff_utc": fixture.kickoff_utc,
                "home_team": fixture.home_team, "away_team": fixture.away_team, "market": market,
                "model_probability": model_p, "bookmaker_probability": market_p, "probability": final,
                "odds": 1 / (market_p * (1 + RETAIL_MARGIN)) if market_p is not None else np.nan,
                "lambda_home": raw["lambda_home"], "lambda_away": raw["lambda_away"],
                "top_scorelines": raw["top_scorelines"],
            })
    legs = pd.DataFrame(rows)
    legs["round"] = betting_round(legs.date)
    legs["match_id"] = legs.fixture
    return legs


def predict_market_fixtures(fixtures: pd.DataFrame, league) -> pd.DataFrame:
    """Market mode: calibrated bookmaker consensus for every market (see market_live.py).

    Expected goals and likeliest scores come from the score matrix the prices imply.
    Fixtures without bookmaker odds are skipped: market mode has nothing to go on.
    """
    calibrators, rho, rows = load_calibrators(league), league_rho(league), []
    odds_columns = ["odds_home", "odds_draw", "odds_away", "odds_over25", "odds_under25"]
    for index, fixture in fixtures.iterrows():
        if fixture[odds_columns].isna().any():
            continue
        fair, (lam, mu), matrix = bookmaker_implied(*fixture[odds_columns].astype(float), rho)
        order = np.argsort(matrix.ravel())[-3:][::-1]
        top = json.dumps([{"score": f"{i // 11}-{i % 11}", "probability": float(matrix.ravel()[i])} for i in order])
        for market in LEG_MARKETS:
            probability = calibrate(fair[market], calibrators.get(market))
            rows.append({
                "fixture": index, "date": fixture.date, "time": fixture.time, "season": fixture.season,
                "kickoff_utc": fixture.kickoff_utc, "home_team": fixture.home_team, "away_team": fixture.away_team,
                "market": market, "model_probability": probability, "bookmaker_probability": fair[market],
                "probability": probability, "odds": 1 / (fair[market] * (1 + RETAIL_MARGIN)),
                "lambda_home": lam, "lambda_away": mu, "top_scorelines": top,
            })
    legs = pd.DataFrame(rows)
    if not legs.empty:
        legs["round"] = betting_round(legs.date)
        legs["match_id"] = legs.fixture
    return legs


def league_context(matches: pd.DataFrame, season: str) -> dict[str, dict]:
    """Current-season table and last-5 form per team (display only; not a model input:
    the table was tested as a predictor and did not help, see PROJECT.md section 7)."""
    played = matches[(matches.season == season) & matches.home_goals.notna()].sort_values("date")
    table: dict[str, dict] = {}
    for m in played.itertuples():
        for team, scored, conceded in ((m.home_team, m.home_goals, m.away_goals), (m.away_team, m.away_goals, m.home_goals)):
            row = table.setdefault(team, {"played": 0, "won": 0, "drawn": 0, "lost": 0, "points": 0, "gd": 0,
                                          "gf": 0, "ga": 0, "form": []})
            result = "W" if scored > conceded else "D" if scored == conceded else "L"
            row["played"] += 1
            row[{"W": "won", "D": "drawn", "L": "lost"}[result]] += 1
            row["ga"] += int(conceded)
            row["points"] += {"W": 3, "D": 1, "L": 0}[result]
            row["gd"] += int(scored - conceded)
            row["gf"] += int(scored)
            row["form"] = (row["form"] + [result])[-5:]          # oldest -> newest
    order = sorted(table, key=lambda t: (-table[t]["points"], -table[t]["gd"], -table[t]["gf"], t))
    return {team: {"position": i + 1, "teams": len(order), **table[team]} for i, team in enumerate(order)}


def league_tables(context: dict[str, dict], league_of: dict[str, str]) -> dict[str, list[dict]]:
    """Full current tables per league code, in position order (display only)."""
    tables: dict[str, list[dict]] = {}
    for team, row in context.items():
        if team in league_of:
            tables.setdefault(league_of[team], []).append({"team": team, **{k: v for k, v in row.items() if k != "teams"}})
    return {code: sorted(rows, key=lambda r: r["position"]) for code, rows in tables.items()}


BEST_PICK_MIN_ODDS = 1.20
# PROJECT.md task 11: the owner wants only over-goals markets in live slips and headline picks.
# Keep these markets in the model and SLIP_MARKETS so the established research and gates remain unchanged.
OWNER_EXCLUDED_MARKETS = ("under_2.5", "under_3.5")
MARKET_PRIORITY = ("over_0.5", "over_1.5", "over_2.5", "double_1x", "double_x2", "double_12",
                   "home_1up", "away_1up", "home_win", "away_win")


def best_pick(legs: pd.DataFrame, blocked: set[tuple[str, str]]) -> dict | None:
    """The match's headline pick on the Matches page: the most likely slip-eligible market (gates and
    monitoring respected) that pays at least BEST_PICK_MIN_ODDS; ties go to the owner's market priority.
    Display only: it is a likelihood headline, not a value bet."""
    pool = legs[legs.market.isin(SLIP_MARKETS) & ~legs.market.isin(OWNER_EXCLUDED_MARKETS)
                & legs.odds.notna() & (legs.odds >= BEST_PICK_MIN_ODDS)]
    pool = pool[[(lg, m) not in blocked for lg, m in zip(pool.league, pool.market)]] if "league" in pool else pool
    if pool.empty:
        return None
    pool = pool.assign(rank=pool.market.map({m: i for i, m in enumerate(MARKET_PRIORITY)}))
    row = pool.sort_values(["probability", "rank"], ascending=[False, True]).iloc[0]
    return {"market": row.market, "label": MARKET_LABELS[row.market], "probability": round(float(row.probability), 4),
            "odds": round(float(row.odds), 2), "odds_source": "betpawa" if pd.notna(row.betpawa_odds) else "estimated"}


def head_to_head(history: pd.DataFrame | None, home: str, away: str, n: int = 6, before=None) -> dict | None:
    """Last `n` league meetings of the two teams (either venue) with a summary from this fixture's
    point of view. Display only: not a model input (untested as a predictor)."""
    if history is None or history.empty:
        return None
    if before is not None:                       # a played match's page: only the meetings before it
        history = history[history.date < pd.Timestamp(before).tz_localize(None)]
    pair = history[(((history.home_team == home) & (history.away_team == away))
                    | ((history.home_team == away) & (history.away_team == home))) & history.home_goals.notna()]
    if pair.empty:
        return None
    recent = pair.sort_values("date", ascending=False).head(n)
    home_goals = np.where(recent.home_team == home, recent.home_goals, recent.away_goals)
    away_goals = np.where(recent.home_team == home, recent.away_goals, recent.home_goals)
    total = recent.home_goals + recent.away_goals
    return {
        "meetings": [{"date": pd.Timestamp(m.date).date().isoformat(), "home": m.home_team, "away": m.away_team,
                      "score": [int(m.home_goals), int(m.away_goals)]} for m in recent.itertuples()],
        "home_wins": int((home_goals > away_goals).sum()), "draws": int((home_goals == away_goals).sum()),
        "away_wins": int((home_goals < away_goals).sum()), "avg_goals": round(float(total.mean()), 2),
        "over_2_5": int((total > 2.5).sum()), "btts": int(((recent.home_goals > 0) & (recent.away_goals > 0)).sum()),
        "since": str(history.season.min()),
    }


BACKFILL_DAYS = 14


def backfill_archive(history: dict[str, pd.DataFrame], blocked: set[tuple[str, str]], now: pd.Timestamp) -> int:
    """Fill fields that archive entries saved before 25 Oct 2026 lack, for the last BACKFILL_DAYS days:
    form and table and head-to-head as they stood BEFORE each match, and the best pick from the archived
    Betpawa prices. Display only; probabilities and results are never touched."""
    if not ARCHIVE_DIR.exists():
        return 0
    filled = 0
    for path in sorted(ARCHIVE_DIR.glob("20*.json")):
        if pd.Timestamp(path.stem) < now.normalize() - pd.Timedelta(days=BACKFILL_DAYS):
            continue
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        changed = False
        for fixture in snapshot["fixtures"]:
            code = fixture["league"]["code"] if isinstance(fixture.get("league"), dict) else fixture.get("league", "EPL")
            league_history = history.get(code)
            kickoff = pd.Timestamp(fixture["kickoff_utc"]).tz_localize(None)
            if "context" not in fixture and league_history is not None:
                before = league_history[league_history.date < kickoff]
                season = season_label(current_season_start(kickoff.date()))
                table = league_context(before, season)
                fixture["context"] = {"home": table.get(fixture["home"]), "away": table.get(fixture["away"])}
                changed = True
            if "head_to_head" not in fixture and league_history is not None:
                fixture["head_to_head"] = head_to_head(league_history, fixture["home"], fixture["away"], before=kickoff)
                changed = True
            if "best_pick" not in fixture:
                markets = pd.DataFrame(fixture["markets"])
                if not markets.empty and "betpawa_odds" in markets:
                    markets = markets.assign(league=code, odds=markets.betpawa_odds)
                    fixture["best_pick"] = best_pick(markets, blocked)
                else:
                    fixture["best_pick"] = None
                changed = True
            filled += changed
        if changed:
            path.write_text(json.dumps(snapshot, indent=1), encoding="utf-8")
    return filled


def league_json(code: str) -> dict:
    league = get_league(code)
    return {"code": league.code, "name": league.name, "country": league.country}


def attach_betpawa(legs: pd.DataFrame, betpawa: pd.DataFrame) -> pd.DataFrame:
    """Add real Betpawa odds per leg; slips then use real prices where available."""
    legs = legs.copy()
    if betpawa.empty:
        legs["betpawa_odds"] = np.nan
        legs["betpawa_price_id"] = None
    else:
        betpawa = betpawa if "betpawa_price_id" in betpawa else betpawa.assign(betpawa_price_id=None)
        merged = legs.merge(betpawa[["home_team", "away_team", "market", "kickoff_utc", "betpawa_odds", "betpawa_price_id"]]
                            .rename(columns={"kickoff_utc": "betpawa_kickoff"}),
                            on=["home_team", "away_team", "market"], how="left")
        # Guard against a same-teams fixture on another date (e.g. a cup tie).
        far = (merged.betpawa_kickoff - merged.kickoff_utc).abs() > pd.to_timedelta(1, unit="D")
        merged.loc[far, ["betpawa_odds", "betpawa_price_id"]] = np.nan
        legs = merged.drop(columns="betpawa_kickoff")
    legs["estimated_odds"] = legs.odds
    legs["odds"] = legs.betpawa_odds.fillna(legs.estimated_odds)
    legs["edge"] = legs.probability * legs.betpawa_odds - 1
    legs["price_warning"] = legs.bookmaker_probability * legs.betpawa_odds - 1 > PRICE_MOVE_WARNING
    return legs


def use_fresh_prices(legs: pd.DataFrame) -> pd.DataFrame:
    """Tasks 31/33, owner decision 2026-12-07: chances come from Betpawa's own current 1X2 and over/under 2.5 prices
    with the margin removed, so a chance and its price are from the same moment. A match without all five prices
    keeps the older method for its match page (`mode` unchanged) and stays out of slips."""
    legs = legs.copy()
    for _, group in legs.groupby("fixture"):
        prices = group.set_index("market").betpawa_odds.reindex(list(FALLBACK_MARKETS))
        if not (prices > 1).all():
            continue
        fair, (home, away), matrix = bookmaker_implied(*prices.astype(float), league_rho(group.league.iloc[0]))
        order = np.argsort(matrix.ravel())[-3:][::-1]
        legs.loc[group.index, "probability"] = group.market.map(fair).astype(float)
        legs.loc[group.index, ["lambda_home", "lambda_away"]] = [home, away]
        legs.loc[group.index, "top_scorelines"] = json.dumps(
            [{"score": f"{i // 11}-{i % 11}", "probability": float(matrix.ravel()[i])} for i in order])
        legs.loc[group.index, "mode"] = "fresh"
    legs["edge"] = legs.probability * legs.betpawa_odds - 1
    return legs


def kelly_fraction(probability: float, odds: float) -> float:
    """Full-Kelly stake fraction; the app stakes a quarter of it, capped."""
    return max((probability * odds - 1) / (odds - 1), 0.0) if odds > 1 else 0.0


def value_picks(legs: pd.DataFrame) -> list[dict]:
    """Singles where Betpawa pays more than our fair odds, best edge first."""
    picks = legs[(legs.edge >= VALUE_EDGE) & (legs.probability >= VALUE_MIN_PROBABILITY)]
    picks = picks.sort_values("edge", ascending=False)
    return [_leg_json(row) | {"edge": round(float(row.edge), 4),
                              "kelly": round(kelly_fraction(row.probability, row.betpawa_odds), 4)}
            for row in picks.itertuples()]


def local_day(kickoff_utc: pd.Series) -> pd.Series:
    """Calendar day of each kickoff in the user's time zone, as YYYY-MM-DD."""
    return kickoff_utc.dt.tz_localize("UTC").dt.tz_convert(LOCAL_TZ).dt.strftime("%Y-%m-%d")


def at_least(probabilities, k: int) -> float:
    """P(at least k of the independent legs win): Poisson-binomial tail."""
    distribution = np.array([1.0])
    for p in probabilities:
        distribution = np.convolve(distribution, [1 - p, p])
    return float(distribution[k:].sum())


def flexi_options(probabilities) -> list[dict]:
    """SportyBet Flexi: the ticket wins if at least k of n picks win (fixed, reduced payout)."""
    n = len(probabilities)
    return [{"min_correct": k, "probability": round(at_least(probabilities, k), 4)}
            for k in range(n - 1, max(n - 3, 1), -1)] if n >= 3 else []


def failed_gates() -> set[tuple[str, str]]:
    """League x market pairs that failed the pre-registered gates (PROJECT.md task 1): never slip legs."""
    if not GATES_PATH.exists():
        return set()
    gates = json.loads(GATES_PATH.read_text(encoding="utf-8"))["gates"]
    return {(league, market) for league, markets in gates.items() for market, status in markets.items()
            if status in ("FAIL", "NOT_VALIDATED")}


# Owner decision 2026-12-23 (study in PROJECT.md change log, 22 Dec): Solid and Value replace Safe and Medium.
# Internal names stay "safe"/"medium" so the records, simulation and health checks carry on; the app shows the new names.
LIVE_TIERS = (Tier("safe", 2.20, 3.20, 2, 3), Tier("medium", 3.30, 5.50, 2, 4))
LIVE_RULES = {
    "markets": ("home_win", "away_win", "double_1x", "double_x2", "double_12", "home_1up", "away_1up",
                "over_0.5", "over_1.5", "over_2.5"),
    "min_probability": 0.55,         # every leg
    "min_win_probability": 0.62,     # a pure home or away win
    "weak_cap": {"safe": (0.60, 1)},  # Solid: at most one leg below 60%
}
RULES_TAG = "solid_value"            # on every slip built under LIVE_RULES


def build_slips(legs: pd.DataFrame, blocked: set[tuple[str, str]] | None = None, tiers=TIERS, rules: dict | None = None) -> dict:
    """Tier slips from one day's matches, using only the user's slip markets with a price.

    League x market pairs in `blocked` (default: the failed gates) stay on match pages but never enter a slip.
    `rules` (LIVE_RULES) restricts the picks; a tier with no slip meeting them is skipped, never loosened.
    """
    blocked = failed_gates() if blocked is None else blocked
    league = legs["league"] if "league" in legs else pd.Series("EPL", index=legs.index)
    allowed = pd.Series([(lg, m) not in blocked for lg, m in zip(league, legs.market)], index=legs.index, dtype=bool)
    pool = legs[legs.market.isin(SLIP_MARKETS) & ~legs.market.isin(OWNER_EXCLUDED_MARKETS)
                & allowed & legs.odds.notna() & (legs.odds >= 1.05)]
    if rules:
        pure_win = pool.market.isin(("home_win", "away_win"))
        pool = pool[pool.market.isin(rules["markets"]) & (pool.probability >= rules["min_probability"])
                    & (~pure_win | (pool.probability >= rules["min_win_probability"]))]
    slips = {}
    # Owner rule (task 24): a later slip may reuse a match but never the same pick (match + market).
    key = pd.Series(pool.index if "match_id" not in pool else pool.match_id, index=pool.index).astype(str) + "|" + pool.market
    used: set[str] = set()
    for tier in tiers:
        open_pool = pool[~key.isin(used)]
        weak_cap = rules["weak_cap"].get(tier.name) if rules else None
        picks = best_slip(open_pool, tier, weak_cap) if not open_pool.empty else None
        if picks is None:
            continue
        chosen = pool.loc[picks]
        used.update(key.loc[picks])
        total, win = float(chosen.odds.prod()), float(chosen.probability.prod())
        slips[tier.name] = {
            "total_odds": round(total, 2),
            "win_probability": round(win, 4),
            "odds_source": "betpawa" if chosen.betpawa_odds.notna().all() else "estimated",
            "expected_value": round(win * total - 1, 4),
            "kelly": round(kelly_fraction(win, total), 4),
            "price_warning": bool(chosen.price_warning.any()),
            "flexi": flexi_options(chosen.probability.tolist()),
            "legs": [_leg_json(row) for row in chosen.itertuples()],
        }
    return slips


def _leg_json(row) -> dict:
    return {"date": row.date.date().isoformat(), "time": row.time, "kickoff_utc": row.kickoff_utc.isoformat() + "Z",
            "league": league_json(getattr(row, "league", "EPL")),
            "home": row.home_team, "away": row.away_team,
            "market": row.market, "label": MARKET_LABELS[row.market],
            "probability": round(float(row.probability), 4),
            "estimated_odds": round(float(row.estimated_odds), 2) if pd.notna(row.estimated_odds) else None,
            "betpawa_odds": None if pd.isna(row.betpawa_odds) else round(float(row.betpawa_odds), 2),
            "betpawa_price_id": _price_id(row),
            "fair_odds": round(1 / float(row.probability), 2),
            "price_warning": bool(getattr(row, "price_warning", False))}


def _price_id(row) -> str | None:
    """Betpawa price id of a leg priced by Betpawa (used only to build booking codes)."""
    value = getattr(row, "betpawa_price_id", None)
    if value is None or pd.isna(value) or pd.isna(row.betpawa_odds):
        return None
    return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value)


def outcome(match: pd.Series, market: str) -> bool | None:
    _, actual_column = LEG_MARKETS[market]
    if actual_column.startswith(("actual_under", "actual_btts_no")):
        base = actual_column.replace("under", "over").replace("btts_no", "btts")
        return None if pd.isna(match[base]) else not bool(match[base])
    return None if pd.isna(match[actual_column]) else bool(match[actual_column])


def settlement_actuals(matches: pd.DataFrame) -> pd.DataFrame:
    if "league" not in matches or not matches.league.isin(NEW_LEAGUES).any():
        return add_actuals(matches)
    new = matches.league.isin(NEW_LEAGUES)
    return pd.concat([add_actuals(matches[~new]), score_actuals(matches[new])]).sort_index()


SETTLE_MAX_DAYS = 3


def result_lookup(matches: pd.DataFrame):
    """find(home, away, date) -> settled result row, only if played within SETTLE_MAX_DAYS of `date`.

    The date check matters: a source that swapped home and away (Understat had Rennes v Paris SG
    23 Aug 2026 as Paris SG v Rennes) must never settle the real reverse fixture months later.
    """
    settled = settlement_actuals(matches)
    rows = {(r.home_team, r.away_team, r.season): r for _, r in settled.iterrows()}

    def find(home: str, away: str, date) -> pd.Series | None:
        day = pd.Timestamp(date)
        if "league" in settled:
            candidates = settled[(settled.home_team == home) & (settled.away_team == away)
                                 & settled.league.isin(NEW_LEAGUES)]
            candidates = candidates[(candidates.date - day).abs() <= pd.Timedelta(days=SETTLE_MAX_DAYS)]
            if not candidates.empty:
                return candidates.iloc[(candidates.date - day).abs().argmin()]
        row = rows.get((home, away, season_label(current_season_start(day.date()))))
        if row is None or abs((pd.Timestamp(row.date).normalize() - day.normalize()).days) > SETTLE_MAX_DAYS:
            return None
        return row
    return find


def merge_results(official: pd.DataFrame, fast: pd.DataFrame) -> pd.DataFrame:
    """Official results plus same-night ones not yet in them. A fast row is dropped when the official data
    has the same two teams within 2 days in either order (so a home/away swap is not counted twice)."""
    if official.empty or fast.empty:
        return pd.concat([official, fast], ignore_index=True)
    known = {(frozenset((r.home_team, r.away_team)), pd.Timestamp(r.date).normalize()) for r in official.itertuples()}
    keep = [not any((frozenset((r.home_team, r.away_team)), pd.Timestamp(r.date).normalize() + pd.Timedelta(days=d)) in known
                    for d in (-2, -1, 0, 1, 2)) for r in fast.itertuples()]
    return pd.concat([official, fast[np.array(keep, dtype=bool)]], ignore_index=True)


def update_history(round_id: str | None, slips: dict, matches: pd.DataFrame, now: pd.Timestamp,
                   final: bool = False) -> list[dict]:
    """Store this round's slips (until final or first kickoff) and settle finished legs.

    `final` is the run shortly before the day's first match: its slips are the ones the owner places,
    so they are marked final and never replaced; earlier (preview) slips it does not keep are dropped.
    """
    LIVE_DIR.mkdir(parents=True, exist_ok=True)
    history = json.loads(HISTORY_PATH.read_text(encoding="utf-8")) if HISTORY_PATH.exists() else []
    if round_id and final:
        history = [entry for entry in history if not (entry["round"] == round_id and entry["tier"] not in slips
                                                      and not entry.get("final") and _not_started(entry, now))]
    if round_id and any(entry["round"] == round_id and entry.get("final") for entry in history):
        slips = {}      # the day is final: later runs settle and collect prices but never add or change slips
    if round_id and slips:
        # Each tier's slip is frozen once final or once its first leg kicks off, so the history
        # only ever records slips that were published before any of their matches.
        for tier, slip in slips.items():
            first_kickoff = min(pd.Timestamp(leg["kickoff_utc"]).tz_localize(None) for leg in slip["legs"])
            stored = [entry for entry in history if entry["round"] == round_id and entry["tier"] == tier]
            frozen = stored and (stored[0].get("final") or not _not_started(stored[0], now))
            if now < first_kickoff and not frozen:
                history = [entry for entry in history if not (entry["round"] == round_id and entry["tier"] == tier)]
                history.append({"round": round_id, "tier": tier, "generated_at": now.isoformat() + "Z", **slip,
                                "final": final})
    find = result_lookup(matches)
    for entry in history:
        for leg in entry["legs"]:
            match = find(leg["home"], leg["away"], leg["date"])
            if match is not None:
                known = outcome(match, leg["market"])
                if known is not None:
                    leg["won"] = known
            leg.setdefault("won", None)  # a source outage must not undo a verified settlement
        results = [leg["won"] for leg in entry["legs"]]
        entry["status"] = ("lost" if False in results else "pending" if None in results else "won")
    HISTORY_PATH.write_text(json.dumps(history, indent=2), encoding="utf-8")
    return history


def _not_started(entry: dict, now: pd.Timestamp) -> bool:
    return all(pd.Timestamp(leg["kickoff_utc"]).tz_localize(None) > now for leg in entry["legs"])


def recent_results(matches: pd.DataFrame, now: pd.Timestamp, days: int = 120) -> list[dict]:
    """Settled outcomes of every leg market for recent matches (the app settles saved picks)."""
    recent = settlement_actuals(matches[matches.date >= now - pd.to_timedelta(days, unit="D")])
    return [{"date": row.date.date().isoformat(), "home": row.home_team, "away": row.away_team,
             "score": [int(row.home_goals), int(row.away_goals)],
             "outcomes": {market: outcome(row, market) for market in LEG_MARKETS}}
            for _, row in recent.sort_values("date", ascending=False).iterrows()]


def displayed_slips(round_id: str | None, slips: dict, history: list[dict], now: pd.Timestamp) -> dict:
    """Slips to show: once a tier's slip has a match under way, show that frozen slip.

    Later runs re-optimise over the matches not yet started, but those slips are
    never recorded, so showing them would let the app and the record disagree.
    """
    day_final = any(entry["round"] == round_id and entry.get("final") for entry in history)
    shown = {} if day_final else {tier: {**slip, "locked": False, "final": False} for tier, slip in slips.items()}
    for entry in history:
        if entry["round"] != round_id:
            continue
        started = not _not_started(entry, now)
        if started or entry.get("final"):   # the recorded slip, complete (Flexi too, to settle it later)
            shown[entry["tier"]] = {k: v for k, v in entry.items() if k not in ("round", "tier", "generated_at")}
            shown[entry["tier"]] |= {"locked": started, "final": bool(entry.get("final"))}
    return shown


def _fixture_key(fixture: dict) -> tuple:
    return fixture["date"], fixture["home"], fixture["away"]


def archive_snapshot(fixtures: list[dict], slips: dict, day: str, now: pd.Timestamp,
                     trial_slip: dict | None = None) -> None:
    """Save a match day's predictions and bets; matches already kicked off keep their earlier prediction."""
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    path = ARCHIVE_DIR / f"{day}.json"
    previous = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"fixtures": []}
    current = {_fixture_key(f): f for f in previous["fixtures"]}
    for fixture in fixtures:
        # The full published record (form, table, head-to-head, every market), so any past or started
        # match can still be opened in the app; only the run-specific id is dropped.
        current[_fixture_key(fixture)] = {key: value for key, value in fixture.items() if key != "id"}
    snapshot = {"date": day, "generated_at": now.isoformat() + "Z",
                "fixtures": sorted(current.values(), key=lambda f: f["kickoff_utc"]),
                # Locked slips are already frozen; unlocked ones are the latest pre-kickoff version.
                "slips": {tier: {k: v for k, v in slip.items() if k != "status"} for tier, slip in slips.items()}}
    if trial_slip is not None:
        snapshot["trial_slip"] = {k: v for k, v in trial_slip.items() if k != "status"}
    elif os.environ.get("TRIAL_DISABLED") != "1" and isinstance(previous.get("trial_slip"), dict) and previous["trial_slip"].get("final"):
        snapshot["trial_slip"] = previous["trial_slip"]
    path.write_text(json.dumps(snapshot, indent=1), encoding="utf-8")


def settle_archive(matches: pd.DataFrame) -> list[dict]:
    """Attach final scores and per-market outcomes to archived predictions; return the index."""
    if not ARCHIVE_DIR.exists():
        return []
    find = result_lookup(matches)
    index = []
    for path in sorted(ARCHIVE_DIR.glob("20*.json"), reverse=True):
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        changed = False
        for fixture in snapshot["fixtures"]:
            if "result" in fixture:
                continue
            match = find(fixture["home"], fixture["away"], fixture["date"])
            if match is not None:
                fixture["result"] = {"score": [int(match.home_goals), int(match.away_goals)],
                                     "outcomes": {m: outcome(match, m) for m in LEG_MARKETS}}
                changed = True
        for slip in snapshot.get("slips", {}).values():
            for leg in slip["legs"]:
                if leg.get("won") is None:
                    match = find(leg["home"], leg["away"], leg["date"])
                    if match is not None:
                        leg["won"] = outcome(match, leg["market"])
                        changed = True
            results = [leg.get("won") for leg in slip["legs"]]
            slip["status"] = "lost" if False in results else "pending" if None in results else "won"
        if changed:
            path.write_text(json.dumps(snapshot, indent=1), encoding="utf-8")
        done = sum("result" in f for f in snapshot["fixtures"])
        index.append({"date": snapshot["date"], "fixtures": len(snapshot["fixtures"]), "settled": done})
    (ARCHIVE_DIR / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    return index


def settled_predictions() -> list[dict]:
    """Last pre-kickoff published prediction of every settled match, oldest first."""
    latest = {}
    for path in sorted(ARCHIVE_DIR.glob("20*.json")) if ARCHIVE_DIR.exists() else []:
        for fixture in json.loads(path.read_text(encoding="utf-8"))["fixtures"]:
            latest[_fixture_key(fixture)] = fixture
    return sorted((f for f in latest.values() if "result" in f), key=lambda f: f["kickoff_utc"])


def load_paused() -> set[tuple[str, str]]:
    return {tuple(pair) for pair in json.loads(PAUSED_PATH.read_text(encoding="utf-8"))} if PAUSED_PATH.exists() else set()


def save_paused(paused: set[tuple[str, str]]) -> None:
    LIVE_DIR.mkdir(parents=True, exist_ok=True)
    PAUSED_PATH.write_text(json.dumps(sorted(paused)), encoding="utf-8")


def realised_slips(history: list[dict]) -> dict:
    """Settled published slips per tier at their published odds, 1 unit each."""
    report = {}
    for tier in ("safe", "medium", "big"):
        settled = [e for e in history if e["tier"] == tier and e.get("status") in ("won", "lost")]
        won = [e for e in settled if e["status"] == "won"]
        profit = sum(e["total_odds"] for e in won) - len(settled)
        report[tier] = {"settled": len(settled), "won": len(won),
                        "predicted": round(sum(e["win_probability"] for e in settled), 2),
                        "profit": round(profit, 2), "roi": round(profit / len(settled), 4) if settled else None}
    return report


def live_record() -> dict:
    """Accuracy of published predictions: last pre-kickoff prediction per settled match."""
    settled = settled_predictions()
    if not settled:
        return {"matches": 0}
    keys = ("home_win", "draw", "away_win")
    ours, market, actual, confident, value_returns = [], [], [], [], []
    for fixture in settled:
        markets = {m["market"]: m for m in fixture["markets"]}
        for m in fixture["markets"]:
            price = m.get("betpawa_odds")
            if (price and fixture["result"]["outcomes"].get(m["market"]) is not None
                    and m["probability"] >= VALUE_MIN_PROBABILITY and m["probability"] * price - 1 >= VALUE_EDGE):
                value_returns.append(price - 1 if fixture["result"]["outcomes"][m["market"]] else -1.0)
        ours.append([markets[k]["probability"] for k in keys])
        market.append([markets[k]["market_probability"] or np.nan for k in keys])
        actual.append([fixture["result"]["outcomes"][k] for k in keys])
        confident += [fixture["result"]["outcomes"][m["market"]] for m in fixture["markets"]
                      if m["probability"] >= 0.7 and fixture["result"]["outcomes"].get(m["market"]) is not None]
    ours, market, actual = np.array(ours), np.array(market, float), np.array(actual, float)
    has_market = ~np.isnan(market).any(axis=1)

    def log_loss(p, rows):
        return float(-np.mean(np.log(np.clip((p[rows] * actual[rows]).sum(axis=1), 1e-9, 1))))

    return {
        "matches": len(settled),
        "result_hit_rate": round(float(np.mean(ours.argmax(axis=1) == actual.argmax(axis=1))), 4),
        "log_loss": round(log_loss(ours, has_market), 4) if has_market.any() else None,
        "market_log_loss": round(log_loss(market, has_market), 4) if has_market.any() else None,
        "confident_picks": len(confident),
        "confident_hit_rate": round(float(np.mean(confident)), 4) if confident else None,
        "value_bets": len(value_returns),
        "value_bets_won": int(sum(r > 0 for r in value_returns)),
        "value_roi": round(float(np.mean(value_returns)), 4) if value_returns else None,
    }


def backtest_summary() -> dict:
    """Solid / Value on past seasons at estimated Betpawa prices (1,337 days, PROJECT.md change log 2026-12-22)."""
    return {"safe": {"slips": 1125, "win_rate": 0.459, "predicted_win_rate": 0.424, "average_odds": 2.22},
            "medium": {"slips": 953, "win_rate": 0.305, "predicted_win_rate": 0.274, "average_odds": 3.33}}


TRIAL_TIMEOUT_SECONDS = 20.0


def _run_day_trial_safely(
    day: str,
    day_legs: pd.DataFrame,
    betpawa: pd.DataFrame,
    main_slips: dict,
    current_season: str,
    now: pd.Timestamp,
    final: bool = False,
) -> dict | None:
    """Run one day's Trial slip inside a 20s wall-clock budget; never raise and never alter main slips."""
    if os.environ.get("TRIAL_DISABLED") == "1":
        return None
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    try:
        from . import trial_slip
        future = executor.submit(
            trial_slip.run_day_trial,
            day,
            day_legs,
            betpawa,
            main_slips,
            current_season,
            now,
            final,
            history_path=LIVE_DIR / "trial_history.json",
        )
        return future.result(timeout=TRIAL_TIMEOUT_SECONDS)
    except concurrent.futures.TimeoutError:
        print(f"Trial slip timed out for {day} (>{TRIAL_TIMEOUT_SECONDS:.0f}s budget); continuing without Trial")
        return None
    except Exception as error:
        print(f"Trial slip unavailable for {day} ({error}); continuing without Trial")
        return None
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-refresh", action="store_true", help="use cached data, skip downloads")
    parser.add_argument("--final", action="store_true",
                        help="final run before today's first match: today's slips become final (never replaced)")
    args = parser.parse_args()
    now = pd.Timestamp(datetime.now(timezone.utc)).tz_localize(None)

    if args.no_refresh:
        matches, goals = pd.read_parquet(MATCHES_PATH), pd.read_parquet(GOALS_PATH)
    else:
        matches, goals = build(refresh_current=True)

    # Premier League: our blended model, exactly as validated.
    parts, model_info, model_weight = [], {}, None
    fixtures = add_betpawa_fixtures(load_fixtures(now, matches, "EPL"), betpawa_prices("EPL"), now, matches, "EPL")
    fallback = {("EPL", h, a) for h, a, src in zip(fixtures.home_team, fixtures.away_team, fixtures.odds_source) if src == "betpawa"}
    if not fixtures.empty:
        model, model_info = fit_live_model(matches, fixtures, now)
        model_weight = fit_model_weight(pd.read_parquet(LEGS_PATH))
        epl = predict_fixtures(fixtures, model, matches, goals, fit_calibrators(matches), model_weight)
        parts.append(epl.assign(league="EPL", mode="blended"))
    next_fixture_id = len(fixtures)

    # Market-mode leagues: calibrated bookmaker consensus. Only the current season is fetched,
    # to know which matches are played and to settle bets. A failing league is skipped.
    season_start = current_season_start(now.date())
    settle_matches = [matches]
    current_season = season_label(season_start)
    context = league_context(matches, current_season)
    league_of = {team: "EPL" for team in context}
    h2h_history = {"EPL": matches}        # all seasons per league, for head-to-head (display only)
    for code, mode in LIVE_LEAGUES.items():
        if mode != "market":
            continue
        try:
            if code in NEW_LEAGUES:
                current = load_history(code, start=season_start, refresh_current=not args.no_refresh)
            else:
                current, _ = build(refresh_current=not args.no_refresh, league=code, write=False, start=season_start)
            settle_matches.append(current)
            league_ctx = league_context(current, current_season)
            context.update(league_ctx)
            league_of.update({team: code for team in league_ctx})
            past = (load_history(code, end=season_start - 1) if code in NEW_LEAGUES else
                    pd.read_parquet(paths(code).matches) if paths(code).matches.exists() else current.iloc[0:0])
            h2h_history[code] = (pd.concat([past, current], ignore_index=True)
                                 .drop_duplicates(["season", "home_team", "away_team"], keep="last"))
            league_fixtures = add_betpawa_fixtures(load_fixtures(now, current, code), betpawa_prices(code), now, current, code)
            fallback |= {(code, h, a) for h, a, src in zip(league_fixtures.home_team, league_fixtures.away_team,
                                                            league_fixtures.odds_source) if src == "betpawa"}
            league_fixtures.index = league_fixtures.index + next_fixture_id
            next_fixture_id += len(league_fixtures)
            league_legs = predict_market_fixtures(league_fixtures, code)
            if not league_legs.empty:
                parts.append(league_legs.assign(league=code, mode="market"))
            print(f"{get_league(code).name}: {league_legs.fixture.nunique() if not league_legs.empty else 0} fixtures")
        except Exception as error:
            print(f"{get_league(code).name} skipped this run: {error}")
    # No upcoming fixtures anywhere (e.g. football-data has not posted the midweek round yet): still settle
    # results, update archive, tables and monitoring, and publish, just without new predictions or slips.
    if not parts:
        print("No upcoming fixtures in any live league: settling and publishing without new slips")
    legs = pd.concat(parts, ignore_index=True) if parts else None
    # Settle from Understat the same night; football-data rows (when they arrive days later) take over.
    fast = []
    for code in LIVE_LEAGUES:
        try:
            fast.append(espn_results(code, now) if code in NEW_LEAGUES else understat_results(code, season_start))
        except Exception as error:
            source = "ESPN" if code in NEW_LEAGUES else "Understat"
            print(f"{source} results unavailable for {get_league(code).name} ({error})")
            continue
        # Tables, form and head-to-head also include tonight's results (football-data lags days).
        combined = merge_results(h2h_history.get(code, fast[-1].iloc[0:0]), fast[-1])
        if args.no_refresh and research_online(args.no_refresh):   # Understat outage: the cached results are old
            try:
                combined = merge_results(combined, latest_scores(code)).drop_duplicates(
                    ["season", "home_team", "away_team"], keep="first")
            except Exception as error:
                print(f"Newer scores unavailable for {get_league(code).name} ({error}); table from cached results")
        h2h_history[code] = combined
        league_ctx = league_context(combined, current_season)
        context.update(league_ctx)
        league_of.update({team: code for team in league_ctx})
    official = pd.concat(settle_matches, ignore_index=True)
    all_matches = merge_results(official, pd.concat(fast, ignore_index=True) if fast else official.iloc[0:0])

    betpawa_parts = []
    for code in (legs.league.unique() if legs is not None else []):
        betpawa_parts.append(betpawa_prices(code).assign(league=code))  # fetched once per run
    betpawa = (pd.concat(betpawa_parts, ignore_index=True) if betpawa_parts
               else pd.DataFrame(columns=["home_team", "away_team", "market", "kickoff_utc", "betpawa_odds"]))
    print(f"Betpawa: {len(betpawa)} prices across {len(betpawa_parts)} leagues")
    today = local_day(pd.Series([now])).iloc[0]
    try:
        log_research_prices(betpawa, now)
    except Exception as error:
        print(f"Research price logging unavailable ({error})")
    try:   # research only (task 23): never used in predictions, slips or the app; downloads, so not with --no-refresh
        if research_online(args.no_refresh):
            from .research_leagues import run_research_safely
            run_research_safely(now, _fixtures_csv())
    except Exception as error:
        print(f"Research leagues unavailable ({error})")
    if legs is not None:
        legs = use_fresh_prices(attach_betpawa(legs, betpawa))
        legs["day"] = local_day(legs.kickoff_utc)
        log_prices(legs, now)
    # Settle first, so the per bet type monitor sees the newest results before slips are built.
    settle_archive(all_matches)
    pairs = pair_monitor(settled_predictions(), SLIP_MARKETS, load_paused())
    paused = {(row["league"], row["market"]) for row in pairs if row["status"] == "paused"}
    save_paused(paused)
    blocked = failed_gates() | paused
    days = []
    for day, day_legs in (legs.groupby("day", sort=True) if legs is not None else []):
        fresh_legs = day_legs[day_legs["mode"] == "fresh"]
        slips = {tier: slip | {"method": "fresh", "rules": RULES_TAG}
                 for tier, slip in build_slips(fresh_legs, blocked, LIVE_TIERS, LIVE_RULES).items()}
        history = update_history(day, slips, all_matches, now, final=args.final and day == today)
        shown = displayed_slips(day, slips, history, now)
        try:   # Betpawa booking codes: optional, a failure only means no code is shown. Also in the
            # --no-refresh fallback (Betpawa prices are fetched there too); legs without a Betpawa
            # price id (e.g. tests) never reach Betpawa.
            shown = add_booking_codes(shown, now)
        except Exception as error:
            print(f"Booking codes unavailable ({error})")
        day_entry = {"date": day, "fixtures": sorted(int(f) for f in day_legs.fixture.unique()),
                     "first_kickoff_utc": day_legs.kickoff_utc.min().isoformat() + "Z",
                     "final": any(slip["final"] for slip in shown.values()),
                     "value_picks": value_picks(day_legs),
                     "slips": shown}
        trial_shown = _run_day_trial_safely(day, fresh_legs.assign(bookmaker_probability=fresh_legs.probability), betpawa, shown, current_season, now,
                                            final=args.final and day == today)
        if trial_shown is not None:
            try:   # same verified Betpawa booking code as the main slips; a failure only means no code
                trial_shown = add_booking_codes({"trial": trial_shown}, now)["trial"]
            except Exception as error:
                print(f"Trial booking code unavailable ({error})")
            day_entry["trial_slip"] = trial_shown
            day_entry["final"] = day_entry["final"] or bool(trial_shown.get("final"))   # a Trial-only day ends its final runs too
        days.append(day_entry)
    if not days:
        history = update_history(None, {}, all_matches, now)
        if os.environ.get("TRIAL_DISABLED") != "1":
            try:
                from . import trial_slip
                trial_slip.update_trial_history(None, None, now, history_path=LIVE_DIR / "trial_history.json")
            except Exception as error:
                print(f"Trial slip settlement unavailable ({error})")

    output = {
        "generated_at": now.isoformat() + "Z",
        "model": {**model_info, "market_blend_model_weight": model_weight, "retail_margin": RETAIL_MARGIN,
                  "league_modes": LIVE_LEAGUES},
        "backtest": backtest_summary(),
        "time_zone": LOCAL_TZ,
        "fixtures": [
            {
                "id": int(fixture_id), "league": league_json(group.league.iloc[0]), "mode": group["mode"].iloc[0],
                "date": group.date.iloc[0].date().isoformat(), "time": group.time.iloc[0],
                "kickoff_utc": group.kickoff_utc.iloc[0].isoformat() + "Z",
                "home": group.home_team.iloc[0], "away": group.away_team.iloc[0],
                "context": {"home": context.get(group.home_team.iloc[0]), "away": context.get(group.away_team.iloc[0])},
                "odds_source": "betpawa" if (group.league.iloc[0], group.home_team.iloc[0], group.away_team.iloc[0]) in fallback else "average",
                "head_to_head": head_to_head(h2h_history.get(group.league.iloc[0]), group.home_team.iloc[0], group.away_team.iloc[0]),
                "best_pick": best_pick(group, blocked),
                "day": group["day"].iloc[0],
                "expected_goals": [round(float(group.lambda_home.iloc[0]), 2), round(float(group.lambda_away.iloc[0]), 2)],
                "top_scorelines": json.loads(group.top_scorelines.iloc[0]),
                "has_market_odds": bool(group.bookmaker_probability.notna().all()),
                "markets": [
                    {"market": row.market, "label": MARKET_LABELS[row.market],
                     "probability": round(float(row.probability), 4),
                     "model_probability": round(float(row.model_probability), 4),
                     "market_probability": None if pd.isna(row.bookmaker_probability) else round(float(row.bookmaker_probability), 4),
                     "fair_odds": round(1 / float(row.probability), 2),
                     "betpawa_odds": None if pd.isna(row.betpawa_odds) else round(float(row.betpawa_odds), 2)}
                    for row in group.itertuples()
                ],
            }
            for fixture_id, group in (legs.groupby("fixture", sort=True) if legs is not None else [])
        ],
        "days": days,
        "value_rules": {"min_edge": VALUE_EDGE, "min_probability": VALUE_MIN_PROBABILITY},
        "history": history,
        "results": recent_results(all_matches, now),
        "tables": league_tables(context, league_of),
    }
    for day in days:
        archive_snapshot([f for f in output["fixtures"] if f["day"] == day["date"]],
                         day["slips"], day["date"], now, trial_slip=day.get("trial_slip"))
    print(f"Archive backfill: {backfill_archive(h2h_history, blocked, now)} older entries completed")
    output["archive"] = settle_archive(all_matches)
    if os.environ.get("TRIAL_DISABLED") != "1":
        try:
            from . import trial_slip
            trial_slip.settle_trial_files(ARCHIVE_DIR, history_path=LIVE_DIR / "trial_history.json")
        except Exception as error:
            print(f"Trial archive settlement unavailable ({error})")
    output["live_record"] = live_record()
    output["clv"] = clv_report(history)
    try:   # Trial results for the health card (read only; shown, never changes main stakes)
        trial_history = json.loads((LIVE_DIR / "trial_history.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        trial_history = []
    output["health"] = health_check(settled_predictions(), history, SLIP_MARKETS, output["tables"], output["fixtures"],
                                    trial_slips=trial_history if isinstance(trial_history, list) else []) | {
        "pairs": pairs, "slip_legs": slip_leg_monitor(history)}
    output["realised"] = realised_slips(history)
    try:   # simulated Betpawa account (owner 2026-11-27); a failure never blocks publishing
        from .simulation import simulated_account
        output["simulation"] = simulated_account(history, trial_history if isinstance(trial_history, list) else [], now)
    except Exception as error:
        print(f"Simulated account unavailable ({error})")
    try:   # paper tracking only (task 35); a failure never blocks publishing
        from . import value_watch
        output["value_watch"] = value_watch.update(LIVE_DIR / "value_watch.json", legs, _fixtures_csv() if legs is not None else None,
                                                   load_prices(), settled_predictions(), now)
    except Exception as error:
        print(f"Value watch unavailable ({error})")
    print(f"Model health: {output['health']['status']}")
    WEB_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    WEB_DATA_PATH.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"{len(output['fixtures'])} fixtures over {len(days)} days: "
          + "; ".join(f"{d['date']} {len(d['value_picks'])} value picks, slips {'/'.join(d['slips']) or '-'}" for d in days))
    print(f"Wrote {WEB_DATA_PATH}")


if __name__ == "__main__":
    main()
