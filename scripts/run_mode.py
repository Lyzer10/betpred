"""Decide what a scheduled wake-up should do (standard library only, runs before any install).

The workflow is woken every 15 minutes by an external timer (GitHub's own schedule can start
hours late) and at fixed backup times. Each wake-up picks one mode:
  final  - today's first match starts within FINAL_BEFORE minutes and today is not final yet:
           full run with fresh Betpawa prices; today's slips become final; notification.
  full   - a fixed run time (07:00, 13:00, 18:00 Tanzania) has passed since the last full run, or
           football-data has posted upcoming matches (with odds) that we have not published yet
           (e.g. a late midweek round); at most once an hour for that reason.
  prices - a published match kicks off within PRICE_BEFORE minutes, or a slip match has finished without a
           result: log Betpawa prices and settle results only.
  skip   - nothing to do.
Writes `mode=<mode>` to $GITHUB_OUTPUT when set; always prints the decision.
"""
from __future__ import annotations

import csv
import io
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

PREDICTIONS = Path(__file__).resolve().parents[1] / "web" / "public" / "data" / "predictions.json"
TRIAL_HISTORY = Path(__file__).resolve().parents[1] / "engine" / "data" / "live" / "trial_history.json"
EAT = timezone(timedelta(hours=3))           # Tanzania, no daylight saving
FULL_RUNS_EAT = (7, 13, 18)                  # hours of the regular full runs
FINAL_BEFORE = timedelta(minutes=55)         # final run from 55 minutes before the first match
PRICE_BEFORE = timedelta(minutes=35)         # price snapshot for matches starting within 35 minutes
RESULT_AFTER = timedelta(minutes=110)        # a match is usually over ~110 minutes after kick-off
RESULT_GIVE_UP = timedelta(hours=12)         # then leave it to the regular runs (e.g. a postponed match)
FIXTURES_URL = "https://www.football-data.co.uk/fixtures.csv"
LEAGUE_DIVS = {"E0": "EPL", "SP1": "LALIGA", "I1": "SERIEA", "D1": "BUNDES", "F1": "LIGUE1"}
LEAGUE_DIVS.update({"N1": "EREDIV", "B1": "JUPILER", "P1": "PRIMEIRA", "T1": "SUPERLIG"})
NEW_FIXTURES_EVERY = timedelta(minutes=55)   # re-run for newly posted fixtures at most about once an hour


def _utc(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp.replace("Z", "")).replace(tzinfo=timezone.utc)


def posted_upcoming(rows: list[dict], now: datetime) -> dict[str, int]:
    """Matches of our leagues in football-data's fixture list that start after now and carry odds."""
    london = ZoneInfo("Europe/London")
    counts: dict[str, int] = {}
    for row in rows:
        league = LEAGUE_DIVS.get(row.get("Div", ""))
        if not league or not (row.get("AvgH") or row.get("B365H")):
            continue
        try:
            kickoff = datetime.strptime(f"{row['Date']} {row.get('Time') or '15:00'}", "%d/%m/%Y %H:%M").replace(tzinfo=london)
        except ValueError:
            continue
        if kickoff > now:
            counts[league] = counts.get(league, 0) + 1
    return counts


def fetch_fixture_rows() -> list[dict] | None:
    try:
        with urllib.request.urlopen(urllib.request.Request(FIXTURES_URL, headers={"User-Agent": "BetPredz"}), timeout=20) as r:
            return list(csv.DictReader(io.StringIO(r.read().decode("utf-8-sig", errors="replace"))))
    except Exception as error:          # the check is only a shortcut: the fixed runs still happen
        print(f"fixtures.csv unavailable ({error})")
        return None


def new_fixtures_posted(published: dict, now: datetime, rows: list[dict] | None) -> bool:
    if not rows or now - _utc(published["generated_at"]) < NEW_FIXTURES_EVERY:
        return False
    ours: dict[str, int] = {}
    for f in published.get("fixtures", []):
        if _utc(f["kickoff_utc"]) > now:
            code = f["league"]["code"] if isinstance(f.get("league"), dict) else (f.get("league") or "EPL")
            ours[code] = ours.get(code, 0) + 1
    return any(count > ours.get(league, 0) for league, count in posted_upcoming(rows, now).items())


def result_waiting(slips: list[dict], now: datetime) -> bool:
    """A match on an undecided slip should be over but has no result yet."""
    return any(leg.get("won") is None and leg.get("kickoff_utc")
               and RESULT_AFTER <= now - _utc(leg["kickoff_utc"]) <= RESULT_GIVE_UP
               for slip in slips if slip.get("status") == "pending" for leg in slip["legs"])


def decide(published: dict, now: datetime, fixture_rows: list[dict] | None = None) -> str:
    today = now.astimezone(EAT).date().isoformat()
    day = next((d for d in published.get("days", []) if d["date"] == today), None)
    # Trial too: on a day without Solid or Value, the Trial slip still needs its final run.
    open_slips = day and any(not slip.get("locked") for slip in [*day.get("slips", {}).values(), day.get("trial_slip") or {"locked": True}])
    if open_slips and day.get("first_kickoff_utc") and not day.get("final"):
        first = _utc(day["first_kickoff_utc"])
        if now >= first - FINAL_BEFORE:
            return "final"

    local = now.astimezone(EAT)
    due = [local.replace(hour=h, minute=0, second=0, microsecond=0) for h in FULL_RUNS_EAT if local.hour >= h]
    if due and _utc(published["generated_at"]) < max(due).astimezone(timezone.utc):
        return "full"
    if new_fixtures_posted(published, now, fixture_rows):
        return "full"

    if any(now < _utc(f["kickoff_utc"]) <= now + PRICE_BEFORE for f in published.get("fixtures", [])):
        return "prices"
    if result_waiting([*published.get("history", []), *published.get("trial_history", [])], now):
        return "prices"
    return "skip"


def first_run_after_seven(published: dict, now: datetime) -> bool:
    """True for exactly one run per day: the first one at or after 07:00 Tanzania (check-in reminders)."""
    seven = now.astimezone(EAT).replace(hour=7, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    return _utc(published["generated_at"]) < seven <= now


def main() -> None:
    forced = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] not in ("", "auto") else None
    published = json.loads(PREDICTIONS.read_text(encoding="utf-8"))
    try:
        published["trial_history"] = json.loads(TRIAL_HISTORY.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"Trial history unavailable ({error})")
    mode = forced or decide(published, datetime.now(timezone.utc), fetch_fixture_rows())
    morning = str(mode in ("full", "final") and first_run_after_seven(published, datetime.now(timezone.utc))).lower()
    print(f"mode={mode} morning={morning}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            out.write(f"mode={mode}\nmorning={morning}\n")


if __name__ == "__main__":
    main()
