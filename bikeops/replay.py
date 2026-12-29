"""Replays the past week by week, as if live, and compares policies. Copyright (c) 2026 Mohammed Aflah. MIT."""

import tempfile
from dataclasses import asdict, replace
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from . import study
from .alarm import Alarm, input_shift
from .data import weeks_between
from .model import Settings
from .pipeline import Plan, Policy, monday, run_week
from .registry import Registry
from .scores import WeekScore, pooled, score, with_range

# Weeks count from 3 January 2011. Every choice is made on the first 52, which end on 1 January 2012.
CHOOSING = (26, 52)
REPLAY = (53, 104)
SHIFT_RULE = 0.2

NEVER = Policy("never")
MONTHLY = Policy("monthly", every=4)
ON_ALARM = Policy("alarm", on_alarm=True)
UNTESTED = Policy("monthly_untested", every=4, gate=False)


def follow(table: pd.DataFrame, weeks: tuple[int, int], plan: Plan, policy: Policy, level: int = 0) -> dict:
    """Run one policy through the weeks with a real registry in a temporary folder.

    With `level`, forecasts are scaled by how far they were off in total over that many past weeks.
    """
    with tempfile.TemporaryDirectory() as folder:
        registry = Registry(Path(folder))
        scores, versions, alarms = [], [], []
        for week in range(weeks[0], weeks[1] + 1):
            cause = run_week(registry, table, week, plan, policy)
            if level:
                # The alarm must judge the forecasts that were given out, so it sees the scaled ones.
                cause = plan.alarm.cause(scores)
            if cause:
                alarms.append({"week": monday(week), "cause": cause})
            live = registry.live()
            rows = weeks_between(table, week, week)
            scale = 1.0
            if level:
                past = weeks_between(table, week - level, week - 1)
                scale = past["rentals"].sum() / live.model.predict(past).sum()
            scores.append(score(rows, live.model.predict(rows) * scale))
            versions.append(live.number)
        return {"scores": scores, "versions": versions, "alarms": alarms, "log": registry.state()["log"]}


def last_week(table: pd.DataFrame, weeks: tuple[int, int]) -> list[WeekScore]:
    """The same hour of the week before. When that hour is missing, the latest week that has it."""
    hour_of_week = table["at"].dt.day_of_week * 24 + table["at"].dt.hour
    grid = table.assign(slot=hour_of_week).pivot(index="week", columns="slot", values="rentals")
    earlier = grid.ffill().shift(1)
    scores = []
    for week in range(weeks[0], weeks[1] + 1):
        rows = weeks_between(table, week, week)
        scores.append(score(rows, earlier.loc[week, hour_of_week[rows.index]].to_numpy()))
    return scores


def tune(table: pd.DataFrame) -> dict:
    """Pick every setting on 2011: the model by monthly retraining, the alarm on models that are never stale."""
    year = weeks_between(table, 1, CHOOSING[1])
    tried = []
    for half_life, shrink, test_weeks in product((0, 26, 13, 8, 4, 2), (1e-4, 1e-5), (1, 2)):
        plan = Plan(Settings(half_life, shrink), test_weeks, Alarm())
        error = pooled(follow(year, CHOOSING, plan, MONTHLY)["scores"])
        tried.append(
            {"half_life": half_life, "shrink": shrink, "test_weeks": test_weeks, "error": round(error, 4)}
        )
    best = min(tried, key=lambda row: row["error"])
    plan = Plan(Settings(best["half_life"], best["shrink"]), best["test_weeks"], Alarm())
    levels = [
        {"weeks": n, "error": round(pooled(follow(year, CHOOSING, plan, NEVER, n)["scores"]), 4)}
        for n in (1, 2, 4, 8)
    ]
    fresh = study.fresh_year(year, (1, CHOOSING[1]), plan.settings)
    alarm, alarms = study.choose_alarm(fresh)
    return {
        "weeks": [monday(week) for week in CHOOSING],
        "chosen": asdict(replace(plan, alarm=alarm))
        | {"level": min(levels, key=lambda r: r["error"])["weeks"]},
        "models": tried,
        "levels": levels,
        "alarms": alarms,
        "alarm_2011": study.alarm_report(alarm, fresh),
    }


def without_weather(table: pd.DataFrame) -> pd.DataFrame:
    """The same table with every weather value fixed, as if no weather forecast could be had."""
    return table.assign(weather=1, temp_c=15.0, humidity=60.0, wind_kmh=0.0)


def all_policies(table: pd.DataFrame, plan: Plan, level: int) -> dict[str, dict]:
    runs = {
        policy.name: follow(table, REPLAY, plan, policy) for policy in (NEVER, MONTHLY, ON_ALARM, UNTESTED)
    }
    runs["level"] = follow(table, REPLAY, plan, NEVER, level)
    runs["last_week"] = {"scores": last_week(table, REPLAY)}
    return runs


def errors(runs: dict[str, dict]) -> dict[str, list[float]]:
    return {name: with_range(*missed_and_rentals(run["scores"])) for name, run in runs.items()}


def missed_and_rentals(scores: list[WeekScore]) -> tuple[np.ndarray, np.ndarray]:
    return np.array([s.missed for s in scores]), np.array([s.rentals for s in scores])


def gaps_between(runs: dict[str, dict]) -> list[dict]:
    """Every pair of policies on the same weeks. A minus means the first one misses less."""
    names, found = list(runs), []
    for at, first in enumerate(names):
        for second in names[at + 1 :]:
            (a, rentals), (b, _) = (missed_and_rentals(runs[name]["scores"]) for name in (first, second))
            found.append({"first": first, "second": second, "gap": with_range(a - b, rentals)})
            found[-1]["gap_single_weeks"] = with_range(a - b, rentals, block=1)
    return found


def replay(table: pd.DataFrame, plan: Plan, level: int) -> dict:
    """The main result: 2012 week by week, and the alarm measured on models that are never stale."""
    runs = all_policies(table, plan, level)
    blind = all_policies(without_weather(table), plan, level)
    training = weeks_between(table, 1, REPLAY[0] - 1)
    weeks = range(REPLAY[0], REPLAY[1] + 1)
    shifts = [input_shift(training, weeks_between(table, week - 4, week - 1)) for week in weeks]
    fresh = study.fresh_year(table, REPLAY, plan.settings)
    return {
        "weeks": [monday(week) for week in weeks],
        "hours": len(weeks_between(table, *REPLAY)),
        "rentals": [int(s.rentals) for s in runs["never"]["scores"]],
        "errors": errors(runs),
        "gaps": gaps_between(runs),
        "without_weather": {"errors": errors(blind), "gaps": gaps_between(blind)},
        "runs": {name: tell(run) for name, run in runs.items()},
        "input_shift_weeks": sum(shift > SHIFT_RULE for shift in shifts),
        "alarm_2012": study.alarm_report(plan.alarm, fresh),
        "fresh_error": round(pooled(fresh.calm), 4),
    }


def tell(run: dict) -> dict:
    """One policy's story in dates and rounded numbers, for the page."""
    story = {
        "error": [round(s.error, 4) for s in run["scores"]],
        "predicted": [round(s.predicted) for s in run["scores"]],
    }
    if "log" in run:
        story["versions"] = run["versions"]
        story["alarms"] = run["alarms"]
        story["log"] = [entry | {"week": monday(entry["week"])} for entry in run["log"]]
    return story
