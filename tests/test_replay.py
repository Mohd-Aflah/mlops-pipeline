import pytest

from bikeops.data import weeks_between
from bikeops.replay import errors, gaps_between, last_week, tell, without_weather
from bikeops.scores import WeekScore, pooled


def run(missed: list[float]) -> dict:
    """Eight weeks of 100 rentals each, with the given misses."""
    return {"scores": [WeekScore(week, 100.0, 100.0, miss) for week, miss in enumerate(missed, 53)]}


RUNS = {"sharp": run([10] * 8), "dull": run([30] * 8), "mixed": run([0, 0, 0, 0, 40, 40, 40, 40])}


def test_every_pair_of_policies_is_compared_once():
    found = gaps_between(RUNS)
    assert [(gap["first"], gap["second"]) for gap in found] == [
        ("sharp", "dull"),
        ("sharp", "mixed"),
        ("dull", "mixed"),
    ]


def test_a_minus_means_the_first_policy_misses_less():
    sharp_dull, sharp_mixed, _ = gaps_between(RUNS)
    # The two differ by the same 20 rentals in every week, so no drawing of weeks can change the gap.
    assert sharp_dull["gap"] == sharp_dull["gap_single_weeks"] == [-0.2, -0.2, -0.2]
    value, low, high = sharp_mixed["gap"]
    assert value == pytest.approx(-0.1) and low < value < high
    assert low >= -0.3 and high <= 0.1


def test_the_error_of_a_policy_is_pooled_over_its_weeks():
    found = errors(RUNS)
    assert list(found) == list(RUNS)
    assert found["mixed"][0] == pytest.approx(pooled(RUNS["mixed"]["scores"])) == pytest.approx(0.2)
    assert found["dull"] == [0.3, 0.3, 0.3]


def test_without_weather_every_hour_has_the_same_weather(table):
    blind = without_weather(table)
    for name in ("weather", "temp_c", "humidity", "wind_kmh"):
        assert blind[name].nunique() == 1 and table[name].nunique() > 1
    for name in ("at", "week", "hour", "holiday", "rentals"):
        assert blind[name].equals(table[name])


def test_last_week_baseline_copies_the_same_hour_of_the_week_before(table):
    before, now = (weeks_between(table, week, week)["rentals"].to_numpy() for week in (11, 12))
    found = last_week(table, (12, 13))
    assert [s.week for s in found] == [12, 13]
    assert found[0].predicted == before.sum() and found[0].rentals == now.sum()
    assert found[0].missed == abs(now - before).sum()


def test_a_story_has_dates_and_rounded_numbers():
    scores = [WeekScore(53, 3000.0, 2999.6, 1000.0), WeekScore(54, 3000.0, 3100.4, 500.0)]
    log = [{"week": 53, "action": "promoted", "version": 1, "why": "first version"}]
    told = tell({"scores": scores, "versions": [1, 1], "alarms": [], "log": log})
    assert told == {
        "error": [0.3333, 0.1667],
        "predicted": [3000, 3100],
        "versions": [1, 1],
        "alarms": [],
        "log": [{"week": "2012-01-02", "action": "promoted", "version": 1, "why": "first version"}],
    }
    assert log[0]["week"] == 53


def test_a_policy_with_no_model_has_no_versions_in_its_story():
    assert tell(run([10, 20])) == {"error": [0.1, 0.2], "predicted": [100, 100]}
