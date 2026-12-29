"""Measures the alarm itself, on a model that cannot be stale. Copyright (c) 2026 Mohammed Aflah. MIT Licence.

Each week is forecast by a model that saw the weeks on both sides of it, but not that week. Such a model is never
out of date, so every alarm on its scores is a false one. A known change can then be injected from any week on,
and the wait counted.
"""

from collections.abc import Callable
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from .alarm import Alarm
from .data import weeks_between
from .model import Settings, train
from .scores import WeekScore, score, with_range

CALM_WEEKS = 4
LONGEST_WAIT = 12
MOST_FALSE_ALARMS = 1
LENGTHS = (1, 2, 3, 4)
LEVELS = [step / 100 for step in range(5, 61)]
ERRORS = [step / 100 for step in range(15, 61)]


def busier(share: float) -> Callable[[pd.DataFrame], pd.DataFrame]:
    return lambda rows: rows.assign(rentals=(rows["rentals"] * share).round())


def clock_late(rows: pd.DataFrame) -> pd.DataFrame:
    """The feed's clock runs an hour late, so each count is filed under the next hour."""
    return rows.assign(rentals=np.roll(rows["rentals"].to_numpy(), 1))


def cold_sensor(rows: pd.DataFrame) -> pd.DataFrame:
    """The thermometer is stuck at 5 degrees."""
    return rows.assign(temp_c=5.0)


INJECTED = {
    "Demand up 30%": busier(1.3),
    "Demand up 15%": busier(1.15),
    "Demand down 15%": busier(0.85),
    "Demand down 30%": busier(0.7),
    "Clock one hour late": clock_late,
    "Thermometer stuck at 5 °C": cold_sensor,
}


@dataclass(frozen=True)
class FreshYear:
    """A year of scores from models that are never out of date, as it was and with each change injected."""

    calm: list[WeekScore]
    changed: dict[str, list[WeekScore]]


def fresh_year(table: pd.DataFrame, weeks: tuple[int, int], settings: Settings) -> FreshYear:
    calm, changed = [], {name: [] for name in INJECTED}
    year = weeks_between(table, *weeks)
    for week in range(weeks[0], weeks[1] + 1):
        model = train(year[year["week"] != week], settings, centre=week)
        rows = weeks_between(year, week, week)
        calm.append(score(rows, model.predict(rows)))
        for name, change in INJECTED.items():
            altered = change(rows)
            changed[name].append(score(altered, model.predict(altered)))
    return FreshYear(calm, changed)


def firings(alarm: Alarm, scores: list[WeekScore]) -> list[int]:
    """Positions of the weeks after which the alarm fires. It starts afresh each time, as after a retraining."""
    fired, start = [], 0
    for at in range(len(scores)):
        if alarm.cause(scores[start : at + 1]):
            fired.append(at)
            start = at + 1
    return fired


def waits(alarm: Alarm, year: FreshYear, change: str) -> np.ndarray:
    """Weeks until the alarm, for a change that starts in each possible week. Missed ones are infinite."""
    found = []
    for start in range(CALM_WEEKS, len(year.calm) - LONGEST_WAIT + 1):
        stream = year.calm[start - CALM_WEEKS : start] + year.changed[change][start : start + LONGEST_WAIT]
        after = [at - CALM_WEEKS + 1 for at in firings(alarm, stream) if at >= CALM_WEEKS]
        found.append(after[0] if after else np.inf)
    return np.array(found)


def false_alarms(alarm: Alarm, year: FreshYear) -> int:
    return len(firings(alarm, year.calm))


def average_wait(alarm: Alarm, year: FreshYear) -> float:
    """Over all injected changes. A missed one counts as a week more than the longest wait."""
    return float(np.mean([np.minimum(waits(alarm, year, change), LONGEST_WAIT + 1) for change in INJECTED]))


def choose_alarm(year: FreshYear) -> tuple[Alarm, list[dict]]:
    """Of all alarms within the allowed number of false ones, the one that finds injected changes soonest."""
    tried = []
    for weeks in LENGTHS:
        options = []
        for level in LEVELS:
            allowed = (
                a
                for error in ERRORS
                if false_alarms(a := Alarm(weeks, level, error), year) <= MOST_FALSE_ALARMS
            )
            if (alarm := next(allowed, None)) is not None:
                options.append((average_wait(alarm, year), alarm))
        wait, alarm = min(options, key=lambda option: option[0])
        tried.append((wait, alarm))
    rows = [{**asdict(alarm), "wait": round(wait, 2)} for wait, alarm in tried]
    return min(tried, key=lambda option: option[0])[1], rows


def share(flags: np.ndarray) -> list[float]:
    """The share of starting weeks for which something held, with its 95% range."""
    return with_range(flags.astype(float), np.ones(len(flags)))


def alarm_report(alarm: Alarm, year: FreshYear) -> dict:
    found = {}
    for change in INJECTED:
        wait = waits(alarm, year, change)
        caught = np.isfinite(wait)
        found[change] = {
            "starts": len(wait),
            "caught": share(caught),
            "caught_in_4": share(wait <= 4),
            "median_wait": float(np.median(wait)) if np.isfinite(np.median(wait)) else None,
        }
    return {
        "weeks_watched": len(year.calm),
        "false_alarms": false_alarms(alarm, year),
        "longest_wait": LONGEST_WAIT,
        "injected": found,
    }
