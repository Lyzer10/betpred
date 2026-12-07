import pandas as pd

from src import value_watch

NOW = pd.Timestamp("2026-12-05 08:00")
KICKOFF = pd.Timestamp("2026-12-05 15:00")
FIXTURES = pd.DataFrame([{"Div": "E0", "HomeTeam": "Arsenal", "AwayTeam": "Chelsea", "BFEH": 2.0, "BFED": 4.0, "BFEA": 3.96,
                          "BFE>2.5": 1.5, "BFE<2.5": 1.5}])          # goals prices broken (sum 1.33): ignored


def _legs(home_odds):
    return pd.DataFrame([{"league": "EPL", "home_team": "Arsenal", "away_team": "Chelsea", "kickoff_utc": KICKOFF, "market": m, "betpawa_odds": o}
                         for m, o in (("home_win", home_odds), ("away_win", 3.8), ("over_2.5", 3.0))])


def test_first_price_is_judged_once_then_settled(tmp_path):
    path = tmp_path / "watch.json"
    prices = pd.DataFrame([{"home": "Arsenal", "away": "Chelsea", "kickoff_utc": KICKOFF, "market": "home_win",
                            "snapshot_utc": NOW, "betpawa_odds": 2.0}])
    first = value_watch.update(path, _legs(2.1), FIXTURES, prices, [], NOW)
    assert [b["market"] for b in first["open"]] == ["home_win"] and first["roi"] is None
    again = value_watch.update(path, _legs(2.3), FIXTURES, prices, [], NOW)
    assert again["found"] == 1 and again["open"][0]["odds"] == 2.1
    result = {"kickoff_utc": "2026-12-05T15:00:00Z", "home": "Arsenal", "away": "Chelsea", "result": {"outcomes": {"home_win": True}}}
    done = value_watch.update(path, None, None, prices, [result], KICKOFF + pd.Timedelta(hours=3))
    assert (done["settled"], done["won"], done["roi"], done["clv"], done["open"]) == (1, 1, 1.1, 0.05, [])


def test_no_bet_below_the_edge(tmp_path):
    out = value_watch.update(tmp_path / "w.json", _legs(2.0), FIXTURES, pd.DataFrame(columns=["home", "away", "kickoff_utc", "market", "snapshot_utc", "betpawa_odds"]), [], NOW)
    assert out["found"] == 0
