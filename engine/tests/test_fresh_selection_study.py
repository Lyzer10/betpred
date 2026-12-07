import pandas as pd

from src.fresh_selection_study import pick, prepare


def test_same_probabilities_give_same_slips_and_fair_return_equals_cost():
    legs = prepare(pd.DataFrame([
        {"match_id": f"m{i}", "league": "LALIGA", "date": pd.Timestamp("2024-01-06"), "home_team": f"h{i}", "away_team": f"a{i}",
         "market": "home_win", "preview_probability": 0.6, "final_probability": 0.6, "won": 1} for i in range(6)]))
    c, n = pick(legs, "preview_probability", set())[0], pick(legs, "final_probability", set())[0]
    pd.testing.assert_frame_equal(c, n)
    safe = c[c.tier == "safe"].iloc[0]
    assert safe.won and safe.legs == 2
    assert abs(safe.fair * safe.odds - 0.98 ** 2) < 1e-9
