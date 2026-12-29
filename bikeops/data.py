"""Download the bike data, check it and refuse it when it is wrong. Copyright (c) 2026 Mohammed Aflah. MIT."""

import hashlib
import io
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

SOURCE = "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip"
SHA256 = "b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401"
MAX_BYTES = 5_000_000
MONDAY = pd.Timestamp("2011-01-03")

# "casual" and "registered" add up to the answer, so they are never read. "atemp" repeats the temperature.
COLUMNS = [
    "dteday",
    "hr",
    "holiday",
    "weekday",
    "workingday",
    "weathersit",
    "temp",
    "hum",
    "windspeed",
    "cnt",
]

# The lowest and highest value that makes sense for each cleaned column.
LIMITS = {
    "hour": (0, 23),
    "holiday": (0, 1),
    "weather": (1, 4),
    "temp_c": (-30, 45),
    "humidity": (0, 100),
    "wind_kmh": (0, 120),
    "rentals": (0, 5000),
}

# Hurricane Sandy closed the city for 36 of 168 hours. A week with more gaps than this is a broken feed.
MOST_GAPS = 0.3


class BadData(ValueError):
    """The data failed a check, so nothing may be trained on it."""


@dataclass
class Check:
    """One data check. A warning is recorded and the pipeline goes on; a failed check stops it."""

    name: str
    passed: bool
    found: str
    warning: bool = False


def file_hash(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def download(path: Path) -> None:
    """Fetch the UCI file once and refuse it when its bytes differ from the version used here."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(SOURCE, timeout=60) as response:
            content = response.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise BadData("The download is far larger than expected, so it was not saved")
        path.write_bytes(content)
    if file_hash(path) != SHA256:
        raise BadData(f"{path} is not the expected version of the data. Delete it and try again")


def read(path: Path) -> pd.DataFrame:
    """The hourly records as they were published."""
    with zipfile.ZipFile(path) as archive:
        raw = pd.read_csv(io.BytesIO(archive.read("hour.csv")))
    missing = [name for name in COLUMNS if name not in raw]
    if missing:
        raise BadData(f"Columns are missing: {', '.join(missing)}")
    return raw[COLUMNS]


def tidy(raw: pd.DataFrame) -> pd.DataFrame:
    """Plain names and real units. UCI gives the scales: -8 to 39 degrees, humidity / 100 and wind / 67.

    Weeks count from Monday 3 January 2011 as week 1. A humidity of zero does not happen outdoors in
    Washington: it is a failed sensor (all of 10 March 2011), so it is marked as missing.
    """
    day = pd.to_datetime(raw["dteday"])
    humidity = raw["hum"] * 100
    return pd.DataFrame(
        {
            "at": day + pd.to_timedelta(raw["hr"], unit="h"),
            "week": (day - MONDAY).dt.days // 7 + 1,
            "hour": raw["hr"],
            "holiday": raw["holiday"],
            "weather": raw["weathersit"],
            "temp_c": raw["temp"] * 47 - 8,
            "humidity": humidity.where(humidity > 0),
            "wind_kmh": raw["windspeed"] * 67,
            "rentals": raw["cnt"],
        }
    )


def gaps(table: pd.DataFrame) -> pd.Series:
    """How many of the 168 hours each full week lacks."""
    weeks = table.groupby("week")["at"].nunique()
    full = weeks.reindex(range(1, int(table["week"].max())), fill_value=0)
    return 168 - full


def check(raw: pd.DataFrame, table: pd.DataFrame) -> list[Check]:
    """Everything that must hold before training, and the known oddities worth a warning."""
    empty = int(raw.isna().sum().sum())
    checks = [Check("No empty values", empty == 0, f"{empty} empty")]
    outside = {
        name: int(((table[name] < low) | (table[name] > high)).sum()) for name, (low, high) in LIMITS.items()
    }
    wrong = [f"{name}: {count}" for name, count in outside.items() if count]
    checks.append(Check("Values in a sensible range", not wrong, ", ".join(wrong) or "0 outside"))
    repeated = int(table["at"].duplicated().sum())
    checks.append(Check("Each hour appears once", repeated == 0, f"{repeated} repeated"))
    ordered = bool(table["at"].is_monotonic_increasing)
    checks.append(Check("Hours are in order", ordered, "in order" if ordered else "out of order"))
    working = (table["at"].dt.day_of_week < 5) & (table["holiday"] == 0)
    clash = int((working != (raw["workingday"] == 1)).sum())
    clash += int(((table["at"].dt.day_of_week + 1) % 7 != raw["weekday"]).sum())
    checks.append(Check("Weekdays agree with the dates", clash == 0, f"{clash} disagree"))
    lost = gaps(table)
    worst = float(lost.max() / 168) if len(lost) else 1.0
    found = (
        f"{int(lost.sum())} hours missing, at most {int(lost.max())} in one week" if len(lost) else "no weeks"
    )
    checks.append(Check("No week with a broken feed", worst <= MOST_GAPS, found))
    checks.append(Check("No missing hours", not lost.any(), found, warning=True))
    dry = int(table["humidity"].isna().sum())
    checks.append(
        Check(
            "Humidity sensor working", dry == 0, f"{dry} hours of zero humidity, set to missing", warning=True
        )
    )
    return checks


def load(path: Path) -> tuple[pd.DataFrame, list[Check]]:
    """The checked table. Raises when a check fails, so no later step can use bad data."""
    download(path)
    raw = read(path)
    table = tidy(raw)
    checks = check(raw, table)
    failed = [f"{c.name} ({c.found})" for c in checks if not c.passed and not c.warning]
    if failed:
        raise BadData("Data check failed: " + "; ".join(failed))
    return table, checks


def weeks_between(table: pd.DataFrame, first: int, last: int) -> pd.DataFrame:
    """The rows of whole weeks, both ends included."""
    return table[table["week"].between(first, last)]
