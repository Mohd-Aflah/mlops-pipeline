"""One scheduled run: watch the live model, retrain, test and promote. Copyright (c) 2026 Mohammed Aflah. MIT."""

import os
import platform
import subprocess
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd

from .alarm import Alarm
from .data import MONDAY, SHA256, weeks_between
from .model import Settings, train
from .registry import Registry
from .scores import WeekScore, score

# A new version must cut the live one's error by at least this share on the test weeks.
MARGIN = 0.02


@dataclass(frozen=True)
class Plan:
    """The choices made on 2011: how to train, how many newest weeks to test on, and when to worry."""

    settings: Settings
    test_weeks: int
    alarm: Alarm


@dataclass(frozen=True)
class Policy:
    """When to retrain. `gate` tests a new version before it goes live."""

    name: str
    every: int = 0
    on_alarm: bool = False
    gate: bool = True


def monday(week: int) -> str:
    return str((MONDAY + pd.Timedelta(weeks=week - 1)).date())


def week_of(date: str) -> int:
    return (pd.Timestamp(date) - MONDAY).days // 7 + 1


@cache
def code_commit() -> str:
    """The commit that trained the model. A workflow or an image can pass it in."""
    if given := os.environ.get("CODE_COMMIT"):
        return given
    try:
        asked = ["git", "describe", "--always", "--dirty", "--abbrev=40", "--exclude=*"]
        here = Path(__file__).parent
        return subprocess.run(asked, cwd=here, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def scores_since_live(registry: Registry, table: pd.DataFrame, week: int) -> list[WeekScore]:
    """The live version's finished weeks, from the week it took over."""
    live = registry.live().model
    weeks = range(registry.live_since(), week)
    rows = (weeks_between(table, w, w) for w in weeks)
    return [score(r, live.predict(r)) for r in rows]


def make_card(rows: pd.DataFrame, week: int, plan: Plan, test: dict) -> dict:
    return {
        "made_for_week": monday(week),
        "trained_from": str(rows["at"].iloc[0]),
        "trained_through": str(rows["at"].iloc[-1]),
        "trained_hours": len(rows),
        "data_sha256": SHA256,
        "code_commit": code_commit(),
        "settings": asdict(plan.settings),
        "test": test,
        "seen": {
            name: [round(float(rows[name].min()), 1), round(float(rows[name].max()), 1)]
            for name in ("temp_c", "humidity", "wind_kmh")
        },
        "numpy": np.__version__,
        "python": platform.python_version(),
    }


def retrain(registry: Registry, table: pd.DataFrame, week: int, plan: Plan, gate: bool, why: str) -> None:
    """Train on all but the newest weeks, test on those, and promote only a clear winner.

    Neither model has seen the test weeks, and the file that was tested is the file that ships. Without the
    gate, the model trains on every week and goes live untested.
    """
    held_out = plan.test_weeks if gate else 0
    rows = weeks_between(table, 1, week - 1 - held_out)
    model = train(rows, plan.settings)
    if not gate:
        number = registry.save(model, make_card(rows, week, plan, {}))
        registry.promote(number, week, f"{why}, not tested")
        return
    recent = weeks_between(table, week - held_out, week - 1)
    error = score(recent, model.predict(recent)).error
    test = {"weeks": [monday(w) for w in range(week - held_out, week)], "error": round(error, 4)}
    if registry.live_number() is None:
        registry.promote(registry.save(model, make_card(rows, week, plan, test)), week, why)
        return
    live_error = score(recent, registry.live().model.predict(recent)).error
    number = registry.save(model, make_card(rows, week, plan, {**test, "live_error": round(live_error, 4)}))
    verdict = f"{why}, error {error:.1%} against {live_error:.1%}"
    if error <= live_error * (1 - MARGIN):
        registry.promote(number, week, verdict)
    else:
        registry.refuse(number, week, verdict)


def run_week(registry: Registry, table: pd.DataFrame, week: int, plan: Plan, policy: Policy) -> str | None:
    """What the scheduler does each Monday, using only finished weeks. Returns the alarm, if it fired."""
    past = weeks_between(table, 1, week - 1)
    if past.empty or past["week"].iloc[-1] != week - 1:
        raise ValueError(f"There is no data for the week before {monday(week)}")
    if registry.live_number() is None:
        retrain(registry, past, week, plan, policy.gate, "first version")
        return None
    cause = plan.alarm.cause(scores_since_live(registry, past, week))
    if policy.on_alarm and cause:
        retrain(registry, past, week, plan, policy.gate, f"alarm: {cause}")
    elif policy.every and week - registry.state()["log"][-1]["week"] >= policy.every:
        retrain(registry, past, week, plan, policy.gate, "scheduled")
    return cause
