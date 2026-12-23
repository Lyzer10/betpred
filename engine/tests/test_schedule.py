"""Run-mode decisions and the final-slips notification (scripts/run_mode.py, scripts/notify.py)."""
import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sys.path.insert(0, str(SCRIPTS))             # check_prices imports run_mode
run_mode, notify, check_prices = _load("run_mode"), _load("notify"), _load("check_prices")
SLIP = {"total_odds": 2.51, "win_probability": 0.48, "legs": [{}, {}, {}], "locked": False, "final": False}


def _published(generated="2026-10-25T04:05:00Z", final=False, first="2026-10-25T11:30:00Z", locked=False):
    slip = SLIP | {"final": final, "locked": locked}
    return {"generated_at": generated,
            "days": [{"date": "2026-10-25", "first_kickoff_utc": first, "final": final, "slips": {"safe": slip}}],
            "fixtures": [{"kickoff_utc": first}, {"kickoff_utc": "2026-10-25T19:45:00Z"}]}


def _at(hhmm_utc):
    return datetime.fromisoformat(f"2026-10-25T{hhmm_utc}:00").replace(tzinfo=timezone.utc)


def test_final_run_shortly_before_first_match():
    # First match 14:30 Tanzania (11:30 UTC): final from 13:35; not at 13:00.
    assert run_mode.decide(_published(), _at("10:00")) == "full"     # 13:00 run due, not final yet
    assert run_mode.decide(_published(generated="2026-10-25T10:05:00Z"), _at("10:30")) == "skip"
    assert run_mode.decide(_published(generated="2026-10-25T10:05:00Z"), _at("10:40")) == "final"


def test_final_happens_once_and_never_for_started_slips():
    after_final = _published(generated="2026-10-25T10:40:00Z", final=True)
    assert run_mode.decide(after_final, _at("11:00")) == "prices"   # 11:30 kick-off within 35 minutes
    started = _published(generated="2026-10-25T10:05:00Z", locked=True)
    assert run_mode.decide(started, _at("12:00")) == "skip"


def test_regular_full_runs_and_price_snapshots():
    assert run_mode.decide(_published(generated="2026-10-24T20:00:00Z"), _at("04:10")) == "full"   # 07:10
    assert run_mode.decide(_published(generated="2026-10-25T15:05:00Z", final=True), _at("19:20")) == "prices"
    assert run_mode.decide(_published(generated="2026-10-25T15:05:00Z", final=True), _at("18:00")) == "skip"


def test_finished_slip_match_without_result_triggers_settlement():
    published = _published(generated="2026-10-25T15:05:00Z", final=True)
    slip = {"status": "pending", "legs": [{"kickoff_utc": "2026-10-25T16:00:00Z", "won": None}]}
    for key in ("history", "trial_history"):
        assert run_mode.decide(published | {key: [slip]}, _at("17:45")) == "skip"      # still playing
        assert run_mode.decide(published | {key: [slip]}, _at("18:00")) == "prices"
        assert run_mode.decide(published | {key: [slip | {"status": "lost"}]}, _at("18:00")) == "skip"
    old = {"status": "pending", "legs": [{"kickoff_utc": "2026-10-25T05:00:00Z", "won": None}]}
    assert run_mode.decide(published | {"history": [old]}, _at("18:00")) == "skip"     # e.g. postponed


def test_notification_lists_only_final_slips():
    title, body = notify.message(_published(final=True), _at("10:40"))
    assert title == "Today's bets are final · first match 14:30"
    assert body == "Solid: odds 2.51 · 48% chance · 3 matches"
    assert notify.message(_published(final=False), _at("10:40")) is None


def test_checkin_reminder_rides_on_first_final_notification_from_its_date():
    note = "📋 Check-in day: open Claude for the weekly check of the new-market leg counts."
    assert notify.checkin_note("2026-11-15", []) is None                       # not yet
    assert notify.checkin_note("2026-11-16", ["2026-11-08"]) == note           # on the day
    # 16 Nov had no matches (international break): the first match day after carries it, once.
    assert notify.checkin_note("2026-11-21", ["2026-11-08"]) == note
    assert notify.checkin_note("2026-11-22", ["2026-11-08", "2026-11-21"]) is None
    assert notify.checkin_note("2026-12-01", []) is None or "Draw No Bet" in notify.checkin_note("2026-12-01", [])
    assert "300 legs" in notify.checkin_note("2026-12-05", ["2026-11-28"])


def test_notification_adds_booking_code_and_checkin_line():
    published = _published(final=True)
    published["days"][0]["slips"]["safe"]["booking_code"] = "F4OA87M"
    title, body = notify.message(published, _at("10:40"), match_days=[])
    assert body == "Solid: odds 2.51 · 48% chance · 3 matches · Betpawa code F4OA87M"
    published["days"][0]["date"] = "2026-11-28"
    title, body = notify.message(published, datetime(2026, 11, 28, 10, 40, tzinfo=timezone.utc), match_days=[])
    assert body.endswith("📋 Check-in day: open Claude for the team overs / Draw No Bet decision and the closing-odds test.")


def _csv_row(div, date, time, odds=True):
    return {"Div": div, "Date": date, "Time": time, "AvgH": "2.1" if odds else ""}


def test_full_run_when_football_data_posts_matches_we_have_not_published():
    published = {"generated_at": "2026-10-25T05:00:00Z", "days": [], "fixtures": []}
    rows = [_csv_row("I1", "25/10/2026", "18:30"), _csv_row("I1", "25/10/2026", "20:45")]
    # 11:00 Tanzania (08:00 UTC): no fixed run due, but two Serie A matches with odds have just been posted.
    assert run_mode.decide(published, _at("08:00"), rows) == "full"
    # Already published, or published under an hour ago, or posted without odds: no extra run.
    done = published | {"generated_at": "2026-10-25T07:40:00Z"}
    assert run_mode.decide(done, _at("08:00"), rows) == "skip"
    assert run_mode.decide(published, _at("08:00"), [_csv_row("I1", "25/10/2026", "18:30", odds=False)]) == "skip"
    covered = published | {"fixtures": [{"league": {"code": "SERIEA"}, "kickoff_utc": t} for t in
                                         ("2026-10-25T17:30:00Z", "2026-10-25T19:45:00Z")]}
    assert run_mode.decide(covered, _at("08:00"), rows) == "skip"
    # Unknown league codes and past matches do not count; no fixture list at all changes nothing.
    assert run_mode.decide(published, _at("08:00"), [_csv_row("E1", "25/10/2026", "18:30"), _csv_row("I1", "24/10/2026", "18:30")]) == "skip"
    assert run_mode.decide(published, _at("08:00"), None) == "skip"


def test_checkin_reminder_sent_alone_on_a_day_without_matches():
    # 16 Nov 2026 fell in an international break: no final notification existed to carry the reminder.
    morning = datetime(2026, 11, 16, 4, 5, tzinfo=timezone.utc)           # 07:05 Tanzania
    title, body = notify.checkin_today({"days": []}, morning)
    assert "leg counts" in body
    assert notify.checkin_today({"days": []}, datetime(2026, 11, 17, 4, 5, tzinfo=timezone.utc)) is None
    match_day = {"days": [{"date": "2026-11-16"}]}                          # final notification carries it
    assert notify.checkin_today(match_day, morning) is None


def test_morning_flag_is_true_once_per_day():
    seven_five = datetime(2026, 11, 16, 4, 5, tzinfo=timezone.utc)
    assert run_mode.first_run_after_seven({"generated_at": "2026-11-15T15:05:00Z"}, seven_five)
    assert not run_mode.first_run_after_seven({"generated_at": "2026-11-16T04:05:00Z"},
                                              datetime(2026, 11, 16, 10, 5, tzinfo=timezone.utc))
    assert not run_mode.first_run_after_seven({"generated_at": "2026-11-15T15:05:00Z"},
                                              datetime(2026, 11, 16, 3, 50, tzinfo=timezone.utc))


def test_run_fails_when_betpawa_prices_are_missing():
    def published(*modes, kickoff="2026-10-25T14:00:00Z"):
        return {"fixtures": [{"kickoff_utc": kickoff, "mode": m} for m in modes]}
    now = _at("10:00")
    assert check_prices.problem(published("fresh", "fresh", "fresh", "market"), now) is None
    assert "0 of 4" in check_prices.problem(published("market", "market", "market", "blended"), now)
    assert check_prices.problem(published("market", "market"), now) is None                        # too few to judge
    assert check_prices.problem(published(*["market"] * 5, kickoff="2026-10-27T14:00:00Z"), now) is None  # too far ahead
    assert check_prices.problem({"fixtures": []}, now) is None


def test_a_trial_only_day_still_gets_its_final_run_and_notification():
    trial = SLIP | {"final": False, "locked": False}
    published = _published(generated="2026-10-25T10:05:00Z")
    published["days"][0] |= {"slips": {}, "trial_slip": trial}
    assert run_mode.decide(published, _at("10:40")) == "final"
    published["days"][0] |= {"final": True, "trial_slip": trial | {"final": True}}
    assert run_mode.decide(published, _at("10:50")) == "skip"
    assert notify.message(published, _at("10:50"))[1] == "Trial: odds 2.51 · 48% chance · 3 matches"
