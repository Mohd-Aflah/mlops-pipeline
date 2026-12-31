import numpy as np
import pandas as pd
import pytest

from bikeops import study
from bikeops.alarm import Alarm, input_shift
from bikeops.scores import WeekScore, drawn_weeks, with_range

ALARM = Alarm(weeks=2, level=0.1, error=0.3)
GOOD = WeekScore(1, 100, 100, 10)
BUSY = WeekScore(1, 130, 100, 35)
MUDDLED = WeekScore(1, 100, 100, 60)


def test_alarm_says_why():
    assert ALARM.cause([GOOD, GOOD]) is None
    assert ALARM.cause([GOOD, BUSY]) == "rentals 15% above forecast"
    assert ALARM.cause([GOOD, WeekScore(1, 70, 100, 30)]) == "rentals 15% below forecast"
    assert ALARM.cause([GOOD, MUDDLED]) == "misses at 35% of rentals"


def test_a_new_version_is_not_judged_too_soon():
    assert ALARM.cause([BUSY]) is None


def test_only_the_last_weeks_count():
    assert ALARM.cause([BUSY, BUSY, GOOD, GOOD]) is None


def test_the_count_starts_afresh_after_each_alarm():
    assert study.firings(ALARM, [BUSY] * 5) == [1, 3]


def test_wait_is_counted_from_the_change():
    calm = [GOOD] * 20
    year = study.FreshYear(calm, {"up": [BUSY] * 20, "nothing": calm})
    assert study.waits(ALARM, year, "up").tolist() == [1] * 5
    assert np.isinf(study.waits(ALARM, year, "nothing")).all()


def test_strict_limits_that_ring_too_often_are_not_chosen():
    noisy = [WeekScore(1, 118, 100, 20) if week % 5 == 0 else GOOD for week in range(20)]
    year = study.FreshYear(noisy, {change: [BUSY] * 20 for change in study.INJECTED})
    assert study.false_alarms(Alarm(1, 0.1, 0.3), year) == 4
    alarm, tried = study.choose_alarm(year)
    assert study.false_alarms(alarm, year) <= study.MOST_FALSE_ALARMS
    assert [row["weeks"] for row in tried] == [1, 2, 3, 4]


def test_injected_faults_change_what_they_say(table):
    day = table.head(24)
    assert study.clock_late(day)["rentals"].tolist()[1:] == day["rentals"].tolist()[:-1]
    assert study.INJECTED["Demand up 30%"](day)["rentals"].sum() == pytest.approx(
        day["rentals"].sum() * 1.3, rel=0.01
    )
    assert (study.cold_sensor(day)["temp_c"] == 5).all() and (day["temp_c"] != 5).all()


def test_input_shift_sees_weather_but_not_demand(table):
    old, new = table[table["week"] <= 10], table[table["week"] > 10]
    assert input_shift(old, old) == pytest.approx(0)
    assert input_shift(old, new.assign(temp_c=new["temp_c"] + 10)) > 0.2
    assert input_shift(old, new) == input_shift(old, new.assign(rentals=new["rentals"] * 3))


def test_range_holds_the_average_and_narrows_with_more_weeks():
    rng = np.random.default_rng(1)
    few, many = (with_range(rng.normal(10, 3, n), np.full(n, 100)) for n in (12, 200))
    assert few[1] < few[0] < few[2]
    assert many[2] - many[1] < few[2] - few[1]


def test_a_constant_gap_has_no_uncertainty():
    assert with_range(np.full(52, 5.0), np.full(52, 100.0)) == [0.05, 0.05, 0.05]


def test_weeks_are_drawn_in_runs():
    drawn = drawn_weeks(52, block=4, rounds=50)
    assert drawn.shape == (50, 52)
    runs = drawn.reshape(50, 13, 4)
    assert (np.diff(runs, axis=2) % 52 == 1).all()


def test_a_value_on_the_limit_does_not_ring():
    week = WeekScore(1, 125, 100, 50)
    assert Alarm(1, level=0.25, error=0.4).cause([week]) is None
    assert Alarm(1, level=0.24, error=0.4).cause([week]) == "rentals 25% above forecast"
    assert Alarm(1, level=0.25, error=0.39).cause([week]) == "misses at 40% of rentals"
    assert Alarm(1, level=0.24, error=0.39).cause([week]) == "rentals 25% above forecast"


def test_the_weeks_are_judged_together_not_one_by_one():
    low, high = WeekScore(1, 80, 100, 20), WeekScore(2, 120, 100, 20)
    assert ALARM.cause([low, high]) is None
    assert Alarm(1, 0.1, 0.3).cause([low, high]) == "rentals 20% above forecast"


def test_input_shift_is_the_largest_score_of_the_three_inputs():
    spread = pd.DataFrame({name: np.arange(100.0) for name in ("temp_c", "humidity", "wind_kmh")})
    ends = np.repeat([0.0, 99.0], 50)
    # A tenth of the old hours lie in each of ten parts. Half of the new ones lie in the first and half in the last.
    by_hand = 2 * 0.4 * np.log(0.5001 / 0.1001) + 8 * 0.1 * np.log(0.1001 / 0.0001)
    assert input_shift(spread, spread.assign(wind_kmh=ends)) == pytest.approx(by_hand)
    assert input_shift(spread, spread.assign(wind_kmh=ends, temp_c=ends)) == pytest.approx(by_hand)


def test_input_shift_leaves_out_missing_humidity():
    spread = pd.DataFrame({name: np.arange(100.0) for name in ("temp_c", "humidity", "wind_kmh")})
    holes = spread.assign(humidity=spread["humidity"].where(spread.index % 2 == 0))
    assert input_shift(spread, holes) < 0.01
