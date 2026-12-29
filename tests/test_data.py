import zipfile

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
