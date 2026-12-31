import numpy as np
import pandas as pd
import pytest

from bikeops.scores import WeekScore, drawn_weeks, pooled, score, with_range


def test_error_is_all_misses_as_a_share_of_all_rentals():
    rows = pd.DataFrame({"week": [7, 7, 7], "rentals": [10, 0, 30]})
    found = score(rows, np.array([12.0, 5.0, 20.0]))
    assert found == WeekScore(week=7, rentals=40.0, predicted=37.0, missed=17.0)
    assert found.error == pytest.approx(17 / 40)


def test_misses_in_both_directions_add_up():
    rows = pd.DataFrame({"week": [1, 1], "rentals": [10, 30]})
    found = score(rows, np.array([20.0, 20.0]))
    assert found.predicted == found.rentals and found.error == pytest.approx(0.5)


def test_weeks_are_pooled_by_their_rentals():
    quiet, busy = WeekScore(1, 100, 100, 10), WeekScore(2, 300, 300, 90)
    assert pooled([quiet, busy]) == pytest.approx(100 / 400)
    assert pooled([quiet, busy]) != pytest.approx((quiet.error + busy.error) / 2)


def test_the_same_weeks_are_drawn_every_time():
    assert (drawn_weeks(52) == drawn_weeks(52)).all()
    assert drawn_weeks(52).shape == (10_000, 52)


def test_a_year_that_is_no_multiple_of_four_weeks_is_still_drawn_whole():
    drawn = drawn_weeks(10, block=4, rounds=200)
    assert drawn.shape == (200, 10) and set(drawn.ravel()) == set(range(10))


def test_the_range_of_a_share_is_drawn_from_whole_weeks():
    missed, rentals = np.array([0.0, 0, 0, 0, 40, 40, 40, 40]), np.full(8, 100.0)
    value, low, high = with_range(missed, rentals)
    assert value == pytest.approx(0.2)
    # A draw holds two runs of four weeks, so it can be all bad weeks or all good ones.
    assert 0 <= low < value < high <= 0.4


def test_single_weeks_give_a_narrower_range_when_neighbours_are_alike():
    rng = np.random.default_rng(3)
    missed = np.repeat(rng.normal(20, 6, 13), 4)
    rentals = np.full(52, 100.0)
    runs, single = with_range(missed, rentals), with_range(missed, rentals, block=1)
    assert runs[0] == single[0]
    assert single[2] - single[1] < runs[2] - runs[1]
