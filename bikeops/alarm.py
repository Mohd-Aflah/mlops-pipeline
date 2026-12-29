"""Decides when the live model has gone stale. Copyright (c) 2026 Mohammed Aflah. MIT Licence."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .scores import WeekScore, pooled

WATCHED = ("temp_c", "humidity", "wind_kmh")
BINS = 10


@dataclass(frozen=True)
class Alarm:
    """Fires when the live model's last few weeks, taken together, go over either limit.

    `level` is how far total rentals are from the forecast total. It finds growth. `error` is all misses as a
    share of rentals. It finds faults that move rentals between hours, which the total hides.
    """

    weeks: int = 4
    level: float = 0.1
    error: float = 0.3

    def cause(self, since_live: list[WeekScore]) -> str | None:
        """Why it fires, or nothing. A version that is too new to judge never sets it off."""
        if len(since_live) < self.weeks:
            return None
        recent = since_live[-self.weeks :]
        level = sum(s.rentals for s in recent) / sum(s.predicted for s in recent) - 1
        if abs(level) > self.level:
            return f"rentals {abs(level):.0%} {'above' if level > 0 else 'below'} forecast"
        if pooled(recent) > self.error:
            return f"misses at {pooled(recent):.0%} of rentals"
        return None


def input_shift(before: pd.DataFrame, now: pd.DataFrame) -> float:
    """The largest population stability index (PSI) of the weather inputs. Common advice acts above 0.2."""
    worst = 0.0
    for name in WATCHED:
        old, new = before[name].dropna().to_numpy(), now[name].dropna().to_numpy()
        edges = np.unique(np.quantile(old, np.linspace(0, 1, BINS + 1)[1:-1]))
        a, b = (
            np.bincount(np.searchsorted(edges, values), minlength=len(edges) + 1) / len(values) + 1e-4
            for values in (old, new)
        )
        worst = max(worst, float(((b - a) * np.log(b / a)).sum()))
    return worst
