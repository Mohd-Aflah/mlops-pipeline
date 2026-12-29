import numpy as np
import pandas as pd
import pytest

from bikeops.alarm import Alarm
from bikeops.data import tidy
from bikeops.model import Settings
from bikeops.pipeline import Plan


def invented(weeks: int) -> pd.DataFrame:
    """Raw hourly records of an invented city, in the published format, from Monday 3 January 2011."""
    rng = np.random.default_rng(5)
    at = pd.Series(pd.date_range("2011-01-03", periods=weeks * 168, freq="h"))
    hour, weekday = at.dt.hour, (at.dt.day_of_week + 1) % 7
    working = ((weekday > 0) & (weekday < 6)).astype(int)
    rush = np.exp(-(((hour - 17.5) / 3) ** 2)) + working * np.exp(-(((hour - 8) / 1.5) ** 2))
    temp = 0.5 + 0.2 * np.sin(np.arange(len(at)) / 400) + rng.normal(0, 0.03, len(at))
    wet = rng.random(len(at)) < 0.1
    usual = (10 + 250 * rush) * (0.6 + temp) * np.where(wet, 0.5, 1)
    return pd.DataFrame(
        {
            "dteday": at.dt.strftime("%Y-%m-%d"),
            "hr": hour,
            "holiday": 0,
            "weekday": weekday,
            "workingday": working,
            "weathersit": np.where(wet, 3, 1),
            "temp": temp,
            "hum": rng.uniform(0.3, 0.9, len(at)),
            "windspeed": rng.uniform(0, 0.4, len(at)),
            "cnt": rng.poisson(usual),
        }
    )


def grow(table: pd.DataFrame, week: int, share: float) -> pd.DataFrame:
    """The same table with rentals multiplied from one week on."""
    later = table["week"] >= week
    return table.assign(rentals=table["rentals"].where(~later, (table["rentals"] * share).round()))


@pytest.fixture
def raw() -> pd.DataFrame:
    return invented(4)


@pytest.fixture(scope="session")
def table() -> pd.DataFrame:
    return tidy(invented(20))


@pytest.fixture(scope="session")
def plan() -> Plan:
    return Plan(Settings(half_life=4), test_weeks=1, alarm=Alarm(weeks=2, level=0.12, error=0.4))
