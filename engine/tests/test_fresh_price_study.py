import numpy as np
import pandas as pd

from src.fresh_price_study import value_gain


def synthetic(truth):
    rng = np.random.default_rng(1)
    n = 30000
    fair = rng.uniform(0.3, 0.8, n)
    ours = np.clip(fair + rng.normal(0, 0.06, n), 0.05, 0.95)
    p = fair if truth == "betpawa" else ours
    return pd.DataFrame({"date": pd.Timestamp("2026-01-01") + pd.to_timedelta(np.arange(n) // 300, unit="D"),
                         "C": ours, "N2": fair, "odds": 1 / (fair * 1.04), "won": rng.random(n) < p})


def test_value_legs_favour_whichever_probability_is_true():
    assert value_gain(synthetic("betpawa"), "N2")[1] > 0
    assert value_gain(synthetic("ours"), "N2")[2] < 0
