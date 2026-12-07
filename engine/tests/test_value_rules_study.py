import pandas as pd

from src.value_rules_study import fair, sharp_legs, value


def test_sharp_filter_keeps_only_prices_above_the_sharp_fair_price():
    m = pd.DataFrame([{"league": "EPL", "date": pd.Timestamp("2026-01-01"), "home": "a", "away": "b", "FTHG": 2, "FTAG": 1,
                       "PSH": 1.95, "PSD": 3.9, "PSA": 3.9, "P>2.5": 1.95, "P<2.5": 1.95, "B365H": 2.10, "B365A": 3.80, "B365>2.5": 2.0}])
    assert abs(fair(m, ["PSH", "PSD", "PSA"]).iloc[0, 0] - 0.5) < 1e-9
    legs = sharp_legs(m, "B365", "PS", "P")
    assert list(legs.market) == ["home_win", "away_win", "over_2.5"] and list(legs.won) == [True, False, True]
    assert list(value(legs).market) == ["home_win"]
    assert sharp_legs(m.drop(columns="PSD"), "B365", "PS", "P").market.tolist() == ["over_2.5"]
