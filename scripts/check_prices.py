"""Fail the run (GitHub then emails the owner) when the published matches have no usable Betpawa prices.

Slips need a match's 1X2 and over/under 2.5 prices (mode "fresh"). On 14 Dec 2026 Betpawa changed its data
format: every run stayed green for three days while no slips could be built. Runs after publishing.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from run_mode import PREDICTIONS, _utc


def problem(published: dict, now: datetime) -> str | None:
    soon = [f for f in published.get("fixtures", []) if now < _utc(f["kickoff_utc"]) <= now + timedelta(hours=24)]
    fresh = sum(f.get("mode") == "fresh" for f in soon)
    if len(soon) >= 3 and fresh * 2 < len(soon):
        return f"only {fresh} of {len(soon)} matches in the next 24 hours have full Betpawa prices, so slips are missing or thin"
    return None


if __name__ == "__main__":
    found = problem(json.loads(PREDICTIONS.read_text(encoding="utf-8")), datetime.now(timezone.utc))
    if found:
        raise SystemExit(f"::error::Betpawa prices: {found}. Its data format may have changed (engine/src/betpawa.py).")
    print("Betpawa prices: ok")
