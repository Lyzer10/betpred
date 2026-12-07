"""Task 31 (pre-registered in PROJECT.md 2026-12-07): should Betpawa's own fresh price, not the older
football-data average, drive the probabilities? Research only: `python -m src.fresh_price_study`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .accumulators import SLIP_MARKETS, _logit, bookmaker_implied
from .diversity_study import MAIN_LEAGUES
from .favourites_study import whole_day_bootstrap_mean
from .final_churn_study import build_league_legs
from .health import _league_code
from .leagues import ENGINE_DIR
from .market_live import LIVE_LEAGUES, calibrate, league_rho, load_calibrators
from .predict import FALLBACK_MARKETS, OWNER_EXCLUDED_MARKETS, build_slips, failed_gates, settled_predictions

REPORT_PATH = ENGINE_DIR / "reports" / "fresh_price_study.md"
MARKETS = [m for m in SLIP_MARKETS if m not in OWNER_EXCLUDED_MARKETS]
EPL_MARKET_WEIGHT = 0.75      # live EPL blend: 0.25 model, 0.75 market
SEED = 20261207


def losses(p, won) -> np.ndarray:
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return -np.where(np.asarray(won, bool), np.log(p), np.log(1 - p))


def gain(legs: pd.DataFrame, base: str, challenger: str) -> tuple[float, float, float]:
    """Mean log loss saved by the challenger, with a whole-day 95% CI."""
    return whole_day_bootstrap_mean(legs.date, losses(legs[base], legs.won) - losses(legs[challenger], legs.won), seed=SEED)


def value_gain(legs: pd.DataFrame, challenger: str) -> tuple[float, float, float]:
    """Test C: the same gain on legs where the live method sees value."""
    return gain(legs[legs.C * legs.odds > 1].reset_index(drop=True), "C", challenger)


def live_legs(fixtures: list[dict]) -> pd.DataFrame:
    rho = {code: league_rho(code) for code in LIVE_LEAGUES}
    calibrators = {code: load_calibrators(code) for code, mode in LIVE_LEAGUES.items() if mode == "market"}
    rows = []
    for number, f in enumerate(fixtures):
        code, markets = _league_code(f), {m["market"]: m for m in f["markets"]}
        prices = [markets.get(m, {}).get("betpawa_odds") for m in FALLBACK_MARKETS]
        if any(not price or price <= 1 for price in prices):
            continue
        fresh = bookmaker_implied(*prices, rho[code])[0]
        kickoff = pd.Timestamp(f["kickoff_utc"]).tz_localize(None)
        for market in MARKETS:
            m, won = markets[market], f["result"]["outcomes"].get(market)
            if won is None or m.get("market_probability") is None or not m.get("betpawa_odds") or m["betpawa_odds"] < 1.05:
                continue
            if code == "EPL":
                shift = EPL_MARKET_WEIGHT * (_logit(fresh[market]) - _logit(m["market_probability"]))
                n1 = 1 / (1 + np.exp(-(_logit(m["probability"]) + shift)))
            else:
                n1 = calibrate(fresh[market], calibrators[code].get(market))
            rows.append({"match_id": number, "league": code, "date": (kickoff + pd.Timedelta(hours=3)).normalize(),
                         "time": "", "kickoff_utc": kickoff, "home_team": f["home"], "away_team": f["away"], "market": market,
                         "C": m["probability"], "N1": float(n1), "N2": float(fresh[market]), "odds": m["betpawa_odds"],
                         "betpawa_odds": m["betpawa_odds"], "estimated_odds": np.nan, "price_warning": False, "won": bool(won)})
    return pd.DataFrame(rows)


def replay(legs: pd.DataFrame, column: str, blocked) -> pd.DataFrame:
    """Daily slips rebuilt with one probability column; `fair` is the win chance at Betpawa's own fair price."""
    won = {(r.home_team, r.away_team, r.kickoff_utc, r.market): (r.won, r.N2) for r in legs.itertuples()}
    rows = []
    for day, group in legs.groupby("date"):
        for tier, slip in build_slips(group.assign(probability=group[column]), blocked).items():
            facts = [won[(g["home"], g["away"], pd.Timestamp(g["kickoff_utc"]).tz_localize(None), g["market"])] for g in slip["legs"]]
            hit = all(w for w, _ in facts)
            rows.append({"date": day, "tier": tier, "legs": len(facts), "odds": slip["total_odds"], "predicted": slip["win_probability"],
                         "fair": float(np.prod([p for _, p in facts])), "won": hit, "return": hit * slip["total_odds"] - 1})
    return pd.DataFrame(rows)


def main() -> None:
    history = pd.concat([build_league_legs(code, set())[0] for code in MAIN_LEAGUES], ignore_index=True)
    a = gain(history, "preview_probability", "final_probability")
    legs = live_legs(settled_predictions())
    show = lambda g: f"{g[0]:+.5f} ({g[1]:+.5f} to {g[2]:+.5f})"
    value = legs[legs.C * legs.odds > 1]
    lines = ["# Fresh Betpawa price study (task 31)", "",
             f"Test A, history ({len(history):,} legs): gain {show(a)}: {'PASS' if a[1] > 0 else 'FAIL'}.", "",
             f"Live: {legs.match_id.nunique()} matches, {len(legs):,} legs, {legs.date.nunique()} days; "
             f"{len(value):,} legs where the live method sees value.", "",
             "| Method | Test B gain, all legs | Test C gain, value legs | Passes |", "|---|---:|---:|---|"]
    passed = {}
    for name in ("N1", "N2"):
        b, c = gain(legs, "C", name), value_gain(legs, name)
        ok = a[1] > 0 and b[0] > 0 and c[1] > 0
        if ok:
            passed[name] = b[0]
        lines.append(f"| {name} | {show(b)} | {show(c)} | {'yes' if ok else 'no'} |")
    decision = f"ADOPT {max(passed, key=passed.get)}" if passed else "KEEP C"
    lines += ["", f"**Decision: {decision}**", "",
              f"Value legs: live method said {value.C.mean():.1%}, N1 {value.N1.mean():.1%}, N2 {value.N2.mean():.1%}, won {value.won.mean():.1%}; "
              f"return {(value.won * value.odds - 1).mean():+.1%} per unit.", "",
              "## Slips rebuilt on the live days (reported, not deciding)", "",
              "Fair = win chance at Betpawa's own price with the margin removed. Archived prices are each match's last published ones.", "",
              "| Method | Tier | Slips | Legs | Odds | Said | Fair | Won | Expected return at fair | Actual return |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name in ("C", "N1", "N2"):
        for tier, g in replay(legs, name, failed_gates()).groupby("tier", sort=False):
            lines.append(f"| {name} | {tier} | {len(g)} | {g.legs.mean():.1f} | {g.odds.mean():.2f} | {g.predicted.mean():.1%} | {g.fair.mean():.1%} | "
                         f"{g.won.mean():.1%} ({g.won.sum()}) | {(g.fair * g.odds - 1).mean():+.1%} | {g['return'].mean():+.1%} |")
    lines += ["", "## Cost per bet type at Betpawa (no results needed)", "", "| Bet type | Legs | Fair p x odds - 1 | Said | Fair | Won |", "|---|---:|---:|---:|---:|---:|"]
    for market, g in legs.groupby("market"):
        lines.append(f"| {market} | {len(g)} | {(g.N2 * g.odds - 1).mean():+.1%} | {g.C.mean():.1%} | {g.N2.mean():.1%} | {g.won.mean():.1%} |")
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
