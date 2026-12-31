from dataclasses import asdict

import pytest

from bikeops import study
from bikeops.alarm import Alarm
from bikeops.model import Model, Settings, input_names
from bikeops.scores import WeekScore

ALARM = Alarm(weeks=2, level=0.1, error=0.3)
GOOD = WeekScore(1, 100, 100, 10)
BUSY = WeekScore(1, 130, 100, 35)
LATE = [GOOD] * 10 + [BUSY] * 10


def year(changed: list[WeekScore]) -> study.FreshYear:
    """Twenty calm weeks, and the same change under every name."""
    return study.FreshYear([GOOD] * 20, dict.fromkeys(study.INJECTED, changed))


def test_a_wait_is_counted_in_weeks_from_the_start_that_was_tried():
    # The change only shows from week 10 on, so an earlier start waits longer for it.
    assert study.waits(ALARM, year(LATE), "Demand up 30%").tolist() == [7, 6, 5, 4, 3]


def test_a_change_that_is_never_found_counts_as_thirteen_weeks():
    assert study.average_wait(ALARM, year([GOOD] * 20)) == 13
    assert study.average_wait(ALARM, year([BUSY] * 20)) == 1
    half = {name: [BUSY if at % 2 else GOOD] * 20 for at, name in enumerate(study.INJECTED)}
    assert study.average_wait(ALARM, study.FreshYear([GOOD] * 20, half)) == 7


def test_the_report_counts_what_was_found_and_how_soon():
    report = study.alarm_report(ALARM, year(LATE))
    assert (report["weeks_watched"], report["false_alarms"], report["longest_wait"]) == (20, 0, 12)
    assert list(report["injected"]) == list(study.INJECTED)
    found = report["injected"]["Demand down 15%"]
    assert found["starts"] == 5 and found["caught"] == [1.0, 1.0, 1.0] and found["median_wait"] == 5
    share, low, high = found["caught_in_4"]
    assert share == pytest.approx(2 / 5) and 0 <= low <= share <= high <= 1


def test_the_report_says_when_a_change_was_mostly_missed():
    found = study.alarm_report(ALARM, year([GOOD] * 20))["injected"]["Demand up 15%"]
    assert found["caught"] == [0.0, 0.0, 0.0] and found["median_wait"] is None


def test_the_alarm_with_the_shortest_wait_is_chosen():
    # Rentals swing 18% up and down from week to week, and the injected change is a steady 12% up.
    swing = [WeekScore(1, 118, 100, 20) if week % 2 else WeekScore(1, 82, 100, 20) for week in range(20)]
    fresh = study.FreshYear(swing, dict.fromkeys(study.INJECTED, [WeekScore(1, 112, 100, 15)] * 20))
    alarm, tried = study.choose_alarm(fresh)
    # One week at a time cannot tell the change from the swing. Two weeks together can.
    assert tried[0]["weeks"] == 1 and tried[0]["wait"] == 13
    assert alarm.weeks == 2 and study.false_alarms(alarm, fresh) == 0
    best = min(tried, key=lambda row: row["wait"])
    assert asdict(alarm) == {name: best[name] for name in ("weeks", "level", "error")}
    assert best["wait"] == round(study.average_wait(alarm, fresh), 2) < 2


def test_each_week_is_forecast_by_a_model_that_saw_every_other_week(table, monkeypatch):
    trained_on = []

    def remember(rows, settings, centre):
        trained_on.append((sorted(set(rows["week"])), centre))
        return Model(dict.fromkeys(input_names(), 0.0))

    monkeypatch.setattr(study, "train", remember)
    fresh = study.fresh_year(table, (3, 6), Settings())
    assert trained_on == [([w for w in (3, 4, 5, 6) if w != week], week) for week in (3, 4, 5, 6)]
    assert [s.week for s in fresh.calm] == [3, 4, 5, 6]
    # Every weight is zero, so this model says one rental for each hour.
    assert all(s.predicted == 168 for s in fresh.calm)
    assert set(fresh.changed) == set(study.INJECTED)
    for calm, up, late in zip(
        fresh.calm, fresh.changed["Demand up 30%"], fresh.changed["Clock one hour late"], strict=True
    ):
        assert up.rentals == pytest.approx(calm.rentals * 1.3, rel=0.01)
        assert late.rentals == calm.rentals
