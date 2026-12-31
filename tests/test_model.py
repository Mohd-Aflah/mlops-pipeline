import json

import numpy as np
import pandas as pd
import pytest

from bikeops.data import weeks_between
from bikeops.model import (
    DAY_PARTS,
    TEMPERATURES,
    USUAL_HUMIDITY,
    Model,
    Settings,
    between,
    input_names,
    inputs,
    train,
)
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


def test_there_are_256_inputs_and_each_has_its_own_name():
    names = input_names()
    assert len(names) == len(set(names)) == 256


def hours(*at: str, **changed: float) -> pd.DataFrame:
    usual = {"holiday": 0, "weather": 1, "temp_c": 15.0, "humidity": 60.0, "wind_kmh": 0.0}
    return pd.DataFrame([{"at": pd.Timestamp(hour), **usual} | changed for hour in at])


def switched_on(table: pd.DataFrame) -> list[dict[str, float]]:
    """The inputs of each row that are not zero, by name."""
    names, columns = inputs(table)
    return [{name: value for name, value in zip(names, row, strict=True) if value} for row in columns]


def test_a_value_between_two_points_is_shared_by_them_and_flat_outside():
    columns = between(np.array([-20.0, 0.0, 2.5, 36.0, 50.0]), TEMPERATURES)
    assert columns.shape == (5, len(TEMPERATURES))
    assert columns.tolist() == [
        [1, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 1, 0, 0, 0, 0, 0, 0, 0],
        [0, 0.5, 0.5, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 1],
        [0, 0, 0, 0, 0, 0, 0, 0, 1],
    ]


def test_a_holiday_on_a_weekday_is_a_day_off():
    monday, holiday = (
        switched_on(hours("2011-01-03 08:00"))[0],
        switched_on(hours("2011-01-03 08:00", holiday=1))[0],
    )
    saturday = switched_on(hours("2011-01-08 08:00"))[0]
    assert "hour, working day: 8" in monday and "hour, day off: 8" not in monday
    assert (
        "hour, day off: 8" in holiday and "hour, working day: 8" not in holiday and "holiday: yes" in holiday
    )
    assert "hour, day off: 8" in saturday and "holiday: yes" not in saturday
    assert "hour of the week: 8" in monday and "hour of the week: 128" in saturday
    assert "weekday: 0" in monday and "weekday: 5" in saturday


def test_the_day_is_cut_into_parts_at_6_10_16_and_20():
    wet = switched_on(
        hours(*(f"2011-01-03 {hour:02d}:00" for hour in (0, 5, 6, 9, 10, 15, 16, 19, 20, 23)), weather=3)
    )
    parts = [next(name for name in row if name.startswith("wet: ")) for row in wet]
    night, morning, midday, evening, late = ("wet: " + part for part in DAY_PARTS)
    assert parts == [night, night, morning, morning, midday, midday, evening, evening, late, late]


def test_weather_goes_in_with_the_scales_the_names_give():
    mild, hot = switched_on(
        hours("2011-01-03 12:00", "2011-01-08 12:00", temp_c=30.0, wind_kmh=30.0, weather=2)
    )
    assert mild["warmth: midday"] == mild["warmth, working day: midday"] == 1
    assert hot["warmth: midday"] == 1 and "warmth, working day: midday" not in hot
    assert mild["wind: per 20 km/h"] == 1.5 and mild["mist: yes"] == 1 and "wet: midday" not in mild
    assert mild["temperature: 30"] == 1 and mild["humidity: 60"] == 1
    assert "wet: midday" in switched_on(hours("2011-01-03 12:00", weather=4))[0]


def test_a_missing_humidity_counts_as_the_usual_one():
    at = "2011-01-03 12:00"
    assert switched_on(hours(at, humidity=np.nan)) == switched_on(hours(at, humidity=USUAL_HUMIDITY))


@pytest.mark.parametrize("half_life", [0, 3])
def test_a_fitted_model_gets_the_weighted_total_of_its_training_weeks_right(table, half_life):
    rows = weeks_between(table, 1, 10)
    weight = 0.5 ** ((10 - rows["week"]) / half_life) if half_life else 1
    predicted = train(rows, Settings(half_life)).predict(rows)
    assert (weight * predicted).sum() == pytest.approx((weight * rows["rentals"]).sum(), rel=1e-4)


def test_weeks_count_less_the_further_they_are_from_the_centre(table):
    busier = table.assign(rentals=table["rentals"].where(table["week"] < 17, table["rentals"] * 2))
    week = weeks_between(table, 20, 20)
    newest, early = (train(busier, Settings(2), centre).predict(week).sum() for centre in (None, 5))
    assert newest > early * 1.2


def test_training_that_does_not_settle_gives_no_model(table, monkeypatch):
    monkeypatch.setattr("bikeops.model.MOST_STEPS", 1)
    with pytest.raises(ValueError, match="did not settle"):
        train(table, Settings())
