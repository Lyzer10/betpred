"""Task 33 (pre-registered in PROJECT.md 2026-12-07): pick slips by the fresh fair price or the older one?

Research only: `python -m src.fresh_selection_study`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .diversity_study import MAIN_LEAGUES
from .favourites_study import whole_day_bootstrap_mean
from .final_churn_study import build_league_legs
from .fresh_price_study import SEED, gain
from .leagues import ENGINE_DIR
from .predict import build_slips, failed_gates

REPORT_PATH = ENGINE_DIR / "reports" / "fresh_selection_study.md"
# Mean Betpawa cost per bet type (reports/fresh_price_study.md, no match results used).
COST = {"away_1up": -.071, "away_win": -.020, "double_12": -.037, "double_1x": -.055, "double_x2": -.075, "home_1up": -.050,
        "home_win": -.020, "over_0.5": -.019, "over_1.5": -.022, "over_2.5": -.038}


def pick(legs: pd.DataFrame, column: str, blocked) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(slips, the legs in them) chosen each day with one probability column at the same prices."""
    slips, used = [], []
    for day, group in legs.groupby("date"):
        index = {(r.home_team, r.away_team, r.market): i for i, r in zip(group.index, group.itertuples())}
        for tier, slip in build_slips(group.assign(probability=group[column]), blocked).items():
            chosen = group.loc[[index[(g["home"], g["away"], g["market"])] for g in slip["legs"]]]
            total, won = float(chosen.odds.prod()), bool(chosen.won.all())
            slips.append({"date": day, "tier": tier, "legs": len(chosen), "said": float(chosen[column].prod()),
                          "fair": float(chosen.final_probability.prod()), "odds": total, "won": won, "return": won * total - 1})
            used.append(chosen)
    return pd.DataFrame(slips), pd.concat(used, ignore_index=True)


def prepare(legs: pd.DataFrame) -> pd.DataFrame:
    legs = legs.assign(odds=(1 + legs.market.map(COST)) / legs.final_probability, date=legs.date.dt.normalize(), time="",
                       kickoff_utc=legs.date, estimated_odds=np.nan, price_warning=False)
    return legs[legs.odds >= 1.05].assign(betpawa_odds=lambda x: x.odds).reset_index(drop=True)


def main() -> None:
    legs = prepare(pd.concat([build_league_legs(code, set())[0] for code in MAIN_LEAGUES], ignore_index=True))
    blocked = failed_gates()
    c, c_legs = pick(legs, "preview_probability", blocked)
    n, _ = pick(legs, "final_probability", blocked)
    t1 = gain(c_legs, "preview_probability", "final_probability")
    t2 = whole_day_bootstrap_mean(n.date, n.won.astype(float) - n.said, seed=SEED)
    both = n.merge(c, on=["date", "tier"], suffixes=("_n", "_c"))
    t3 = whole_day_bootstrap_mean(both.date, both.return_n - both.return_c, seed=SEED)
    ok = t1[1] > 0 and t2[2] >= 0 and t3[0] > 0
    show = lambda g: f"{g[0]:+.4f} ({g[1]:+.4f} to {g[2]:+.4f})"
    lines = ["# Slip selection by fresh fair price, on history (task 33)", "",
             f"{legs.match_id.nunique():,} matches, {legs.date.nunique():,} days, {len(both):,} matched slips.", "",
             f"- T1 closing beats early on C's own picks: {show(t1)}", f"- T2 N's slips, won minus said: {show(t2)}",
             f"- T3 matched actual return N - C: {show(t3)}", "", f"**{'SUPPORTS N' if ok else 'DOES NOT SUPPORT N'}** (evidence for an owner decision only).", "",
             "| Method | Tier | Slips | Legs | Odds | Said | Fair | Won | Expected return | Actual return |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name, slips in (("C", c), ("N", n)):
        for tier, g in slips.groupby("tier", sort=False):
            lines.append(f"| {name} | {tier} | {len(g)} | {g.legs.mean():.1f} | {g.odds.mean():.2f} | {g.said.mean():.1%} | {g.fair.mean():.1%} | {g.won.mean():.1%} | "
                         f"{(g.fair * g.odds - 1).mean():+.1%} | {g['return'].mean():+.1%} |")
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
