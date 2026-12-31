import zipfile

import pandas as pd
import pytest

from bikeops import data


def pack(raw, path):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("hour.csv", raw.to_csv(index=False))
    return path


@pytest.fixture
def load(tmp_path, monkeypatch):
    """Loads invented records the way the real file is loaded, with its own hash as the expected one."""

    def run(raw):
        path = pack(raw, tmp_path / "bikes.zip")
        monkeypatch.setattr(data, "SHA256", data.file_hash(path))
        return data.load(path)

    return run


def test_good_records_pass_every_check(load, raw):
    table, checks = load(raw)
    assert len(table) == 4 * 168 and all(c.passed for c in checks)
    assert table["week"].tolist() == [w for w in (1, 2, 3, 4) for _ in range(168)]
    assert table["temp_c"].iloc[0] == pytest.approx(raw["temp"].iloc[0] * 47 - 8)


def test_a_different_file_is_refused(raw, tmp_path):
    with pytest.raises(data.BadData, match="not the expected version"):
        data.load(pack(raw, tmp_path / "bikes.zip"))


def test_columns_that_give_away_the_answer_are_never_read(load, raw):
    table, _ = load(raw.assign(casual=raw["cnt"], registered=0))
    assert not {"casual", "registered"} & set(table.columns)


def spoil(raw, column, value, rows=slice(10, 12)):
    raw.loc[rows, column] = value
    return raw


@pytest.mark.parametrize(
    ("damage", "words"),
    [
        (lambda raw: raw.drop(columns="hum"), "Columns are missing: hum"),
        (lambda raw: spoil(raw.astype({"cnt": float}), "cnt", None), "No empty values"),
        (lambda raw: spoil(raw, "temp", 1.6), "temp_c: 3"),
        (lambda raw: spoil(raw, "cnt", -1), "rentals: 3"),
        (lambda raw: spoil(raw, "hr", 9), "Each hour appears once"),
        (lambda raw: raw.iloc[::-1], "Hours are in order"),
        (lambda raw: spoil(raw, "weekday", 5), "Weekdays agree"),
        (lambda raw: raw.drop(index=range(170, 240)), "No week with a broken feed"),
        (lambda raw: raw.drop(index=range(168, 336)), "at most 168 in one week"),
    ],
)
def test_damaged_records_stop_the_pipeline(load, raw, damage, words):
    with pytest.raises(data.BadData, match=words):
        load(damage(raw))


def test_small_gaps_and_a_dead_sensor_are_warnings(load, raw):
    raw = spoil(raw, "hum", 0.0).drop(index=range(200, 205))
    table, checks = load(raw)
    warned = {c.name: c.found for c in checks if not c.passed}
    assert warned == {
        "No missing hours": "5 hours missing, at most 5 in one week",
        "Humidity sensor working": "3 hours of zero humidity, set to missing",
    }
    assert table["humidity"].isna().sum() == 3


def test_a_week_may_lack_three_tenths_of_its_hours_and_no_more(load, raw):
    _, checks = load(raw.drop(index=range(170, 220)))
    assert {c.name: c.found for c in checks if not c.passed} == {
        "No missing hours": "50 hours missing, at most 50 in one week"
    }
    with pytest.raises(data.BadData, match="No week with a broken feed .51 hours missing"):
        load(raw.drop(index=range(170, 221)))


def test_a_holiday_on_a_weekday_must_not_be_a_working_day(load, raw):
    monday = slice(0, 23)
    table, checks = load(spoil(spoil(raw.copy(), "holiday", 1, monday), "workingday", 0, monday))
    assert all(c.passed for c in checks) and table["holiday"].sum() == 24
    with pytest.raises(data.BadData, match="Weekdays agree with the dates .24 disagree"):
        load(spoil(raw, "holiday", 1, monday))


def record(day: str, hour: int, **changed: float) -> dict:
    """One published row."""
    usual = {"holiday": 0, "weekday": 0, "workingday": 0, "weathersit": 1, "temp": 0.5, "hum": 0.5}
    return {"dteday": day, "hr": hour, **usual, "windspeed": 0.5, "cnt": 7} | changed


def test_weeks_run_from_monday_to_sunday_and_count_from_the_first_monday_of_2011():
    hours = [
        ("2011-01-01", 0),
        ("2011-01-02", 23),
        ("2011-01-03", 0),
        ("2011-01-09", 23),
        ("2011-01-10", 0),
        ("2012-01-01", 23),
        ("2012-01-02", 0),
    ]
    table = data.tidy(pd.DataFrame([record(day, hour) for day, hour in hours]))
    assert table["week"].tolist() == [0, 0, 1, 1, 2, 52, 53]
    assert [str(at) for at in table["at"].iloc[[3, 4]]] == ["2011-01-09 23:00:00", "2011-01-10 00:00:00"]


def test_units_are_degrees_per_cent_and_kilometres_an_hour():
    coldest = record("2011-01-03", 5, temp=0.0, hum=0.25, windspeed=1.0)
    table = data.tidy(pd.DataFrame([coldest, record("2011-01-03", 6, temp=1.0)]))
    assert table["temp_c"].tolist() == [-8, 39]
    assert table["humidity"].iloc[0] == 25 and table["wind_kmh"].iloc[0] == 67
    assert table["rentals"].tolist() == [7, 7] and table["hour"].tolist() == [5, 6]


def test_whole_weeks_are_taken_with_both_ends(table):
    rows = data.weeks_between(table, 2, 3)
    assert rows["week"].unique().tolist() == [2, 3] and len(rows) == 2 * 168


class Answer:
    """What the download returns, without the network."""

    def __init__(self, content):
        self.content = content

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def read(self, most):
        return self.content[:most]


def test_a_download_that_is_too_large_is_not_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(data.urllib.request, "urlopen", lambda *_, **__: Answer(b"x" * (data.MAX_BYTES + 5)))
    with pytest.raises(data.BadData, match="far larger than expected"):
        data.download(tmp_path / "data" / "bikes.zip")
    assert not (tmp_path / "data" / "bikes.zip").exists()


def test_a_download_with_other_bytes_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(data.urllib.request, "urlopen", lambda *_, **__: Answer(b"not the data"))
    with pytest.raises(data.BadData, match="not the expected version"):
        data.download(tmp_path / "bikes.zip")


def test_a_file_that_is_already_there_is_not_fetched_again(raw, tmp_path, monkeypatch):
    def fetch(*_, **__):
        raise AssertionError("The file was fetched again")

    path = pack(raw, tmp_path / "bikes.zip")
    monkeypatch.setattr(data.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(data, "SHA256", data.file_hash(path))
    data.download(path)
