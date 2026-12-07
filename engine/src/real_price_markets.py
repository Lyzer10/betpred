"""Task 32 (pre-registered in PROJECT.md 2026-12-07): the other bet types at real Betpawa prices.

Research only: `python -m src.real_price_markets`.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .accumulators import SLIP_MARKETS, _logit, bookmaker_implied
from .betpawa import RESEARCH_MARKETS
from .favourites_study import whole_day_bootstrap_mean
from .half_markets_study import half_market_raw_probabilities
from .health import _league_code
from .leagues import ENGINE_DIR
from .market_live import league_rho
from .new_league_config import FIXED_RHO
from .predict import OWNER_EXCLUDED_MARKETS, settled_predictions
from .prices import load_prices
from .research_status import KEY, LIVE_PRICES_DIR, RESEARCH_PRICES_DIR, THRESHOLD, _last_prices, _results, settled_legs
from .team_goals_dnb_live_study import FAIR_KEYS, fit_historical_platt
from .timing_half_markets_study import half_team_raw_probabilities, timing_market_raw_probabilities
from .trial_slip import CALIBRATORS_PATH, predict_calibrated
from .up_markets_study import raw_up_probabilities_from_matrix

REPORT_PATH = ENGINE_DIR / "reports" / "real_price_markets.md"
CONSENSUS = ["consensus_avgh", "consensus_avgd", "consensus_avga", "consensus_over25", "consensus_under25"]
SEED = 20261207


def raw_probabilities(odds, rho: float, fh: float, ten: float) -> dict[str, float]:
    fair, (home, away), matrix = bookmaker_implied(*odds, rho)
    h, a, decided = matrix.sum(axis=1), matrix.sum(axis=0), fair["home_win"] + fair["away_win"]
    return {"home_over_0.5": 1 - h[0], "away_over_0.5": 1 - a[0], "home_over_1.5": 1 - h[:2].sum(), "away_over_1.5": 1 - a[:2].sum(),
            "dnb_home": fair["home_win"] / decided, "dnb_away": fair["away_win"] / decided,
            **half_market_raw_probabilities(home, away, fh), **half_team_raw_probabilities(home, away, fh),
            **timing_market_raw_probabilities(home, away, ten), **raw_up_probabilities_from_matrix(matrix)}


def build_legs() -> pd.DataFrame:
    results = _results()
    cached = json.loads(CALIBRATORS_PATH.read_text(encoding="utf-8"))["leagues"]
    shares = {code: entry["shares"] for code, entry in cached.items()}
    mean_share = {k: float(np.mean([s[k] for s in shares.values() if k in s])) for k in ("fh", "10min")}
    platt = fit_historical_platt()
    live = settled_legs(_last_prices(LIVE_PRICES_DIR), results).assign(group="live")
    research = settled_legs(_last_prices(RESEARCH_PRICES_DIR), results).assign(group="research")

    raw = {}
    for f in settled_predictions():
        code, fair = _league_code(f), {m["market"]: m.get("market_probability") for m in f["markets"]}
        if all(fair.get(k) for k in FAIR_KEYS):
            share = {**mean_share, **shares.get(code, {})}
            key = (code, f["home"], f["away"], f["kickoff_utc"][:10])
            raw[key] = raw_probabilities([1 / fair[k] for k in FAIR_KEYS], league_rho(code), share["fh"], share["10min"])
    for key, g in research.dropna(subset=CONSENSUS).groupby(KEY):
        raw[key] = raw_probabilities(g[CONSENSUS].iloc[-1].astype(float), FIXED_RHO, mean_share["fh"], mean_share["10min"])

    legs = pd.concat([live, research], ignore_index=True)
    legs["raw"] = [raw.get(tuple(k), {}).get(m, np.nan) for *k, m in legs[[*KEY, "market"]].itertuples(index=False)]
    legs = legs.dropna(subset=["raw"]).reset_index(drop=True)

    def calibrated(code, market, p):
        if (code, market) in platt:
            return float(platt[(code, market)].predict_proba(_logit([p]).reshape(-1, 1))[0, 1])
        params = cached.get(code, {}).get("markets", {}).get(market)
        return p if params is None else predict_calibrated(p, params)

    legs["probability"] = [calibrated(*row) for row in legs[["league", "market", "raw"]].itertuples(index=False)]
    return legs.assign(won=legs.won.astype(int), odds=legs.betpawa_odds.astype(float), date=pd.to_datetime(legs.day))


def slip_market_cost() -> float:
    """Median cost of today's slip markets, measured like the candidates (consensus p, last price before kick-off)."""
    p = load_prices()
    p = p[p.market.isin(set(SLIP_MARKETS) - set(OWNER_EXCLUDED_MARKETS)) & (p.snapshot_utc < p.kickoff_utc) & (p.betpawa_odds >= 1.05)]
    p = p.dropna(subset=["bookmaker_probability"]).sort_values("snapshot_utc").groupby(["home", "away", "kickoff_utc", "market"]).last()
    return float((p.bookmaker_probability * p.betpawa_odds - 1).median())


def summarise(legs: pd.DataFrame, limit: float) -> pd.DataFrame:
    rows = []
    for market in RESEARCH_MARKETS:
        g = legs[legs.market == market].reset_index(drop=True)
        if g.empty:
            continue
        level = whole_day_bootstrap_mean(g.date, g.won - g.probability, seed=SEED)
        back = whole_day_bootstrap_mean(g.date, g.won * g.odds - 1, seed=SEED)
        cost = float((g.raw * g.odds - 1).median())
        status = "WAIT" if len(g) < THRESHOLD else "FAIL" if level[2] < 0 else "ELIGIBLE, too expensive" if cost < limit else "ELIGIBLE, price ok"
        rows.append({"market": market, "n": len(g), "said": g.probability.mean(), "won": g.won.mean(), "level_high": level[2],
                     "cost": cost, "back": back[0], "back_low": back[1], "back_high": back[2], "status": status})
    return pd.DataFrame(rows)


def main() -> None:
    limit = slip_market_cost()
    table = summarise(build_legs(), limit)
    lines = ["# Other bet types at real Betpawa prices (task 32)", "", f"Median cost of today's slip markets: {limit:+.2%}.", "",
             "DNB returns are per decided bet (draws refunded).", "",
             "| Bet type | Legs | Said | Won | Level CI upper | Median cost | Actual return (95% CI) | Result |", "|---|---:|---:|---:|---:|---:|---:|---|"]
    lines += [f"| {r.market} | {r.n} | {r.said:.1%} | {r.won:.1%} | {r.level_high:+.1%} | {r.cost:+.1%} | {r.back:+.1%} ({r.back_low:+.1%} to {r.back_high:+.1%}) | {r.status} |"
              for r in table.itertuples()]
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
