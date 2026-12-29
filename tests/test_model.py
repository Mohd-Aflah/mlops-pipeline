import json

import numpy as np
import pytest

from bikeops.data import weeks_between
from bikeops.model import Model, Settings, input_names, train
from bikeops.scores import score


def test_learns_the_city(table):
    model = train(weeks_between(table, 1, 19), Settings())
    unseen = weeks_between(table, 20, 20)
    assert score(unseen, model.predict(unseen)).error < 0.12


def test_same_rows_give_the_same_file(table):
    first, second = (train(table, Settings()).to_bytes() for _ in range(2))
    assert first == second
    assert first != train(table, Settings(half_life=2)).to_bytes()


def test_newer_weeks_count_more(table):
    busier = table.assign(rentals=table["rentals"].where(table["week"] < 17, table["rentals"] * 2))
    week = weeks_between(table, 20, 20)
    equal, recent = (train(busier, Settings(h)).predict(week).sum() for h in (0, 2))
    assert recent > equal * 1.2


def test_too_little_history_is_refused(table):
    with pytest.raises(ValueError, match="too few to train on"):
        train(weeks_between(table, 1, 7), Settings())


def test_a_missing_humidity_still_gets_a_forecast(table):
    model = train(table, Settings())
    assert np.isfinite(model.predict(table.head(24).assign(humidity=np.nan))).all()


@pytest.mark.parametrize("weight", ["1", "null", "NaN", "[1.0]", '"__import__"'])
def test_a_model_file_may_hold_only_numbers(weight):
    content = Model(dict.fromkeys(input_names(), 0.5)).to_bytes()
    assert Model.from_bytes(content)
    with pytest.raises(ValueError, match="other than numbers"):
        Model.from_bytes(content.replace(b"0.5", weight.encode(), 1))


def test_a_model_made_for_other_inputs_is_refused():
    with pytest.raises(ValueError, match="other inputs"):
        Model.from_bytes(Model({"base: base": 0.5}).to_bytes())


def test_file_round_trip(table):
    model = train(table, Settings())
    assert Model.from_bytes(model.to_bytes()) == model
    assert "wind: per 20 km/h" in json.loads(model.to_bytes())["weights"]
