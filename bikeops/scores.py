"""How wrong the forecasts were, and how sure we can be. Copyright (c) 2026 Mohammed Aflah. MIT Licence."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

BLOCK = 4
ROUNDS = 10_000


@dataclass(frozen=True)
class WeekScore:
    """One week of forecasts, added up over its hours."""

    week: int
    rentals: float
    predicted: float
    missed: float

    @property
    def error(self) -> float:
        """All misses as a share of all rentals, also called WAPE."""
        return self.missed / self.rentals


def score(rows: pd.DataFrame, predicted: np.ndarray) -> WeekScore:
    rentals = rows["rentals"].to_numpy(float)
    missed = np.abs(rentals - predicted).sum()
    return WeekScore(int(rows["week"].iloc[-1]), float(rentals.sum()), float(predicted.sum()), float(missed))


def pooled(scores: list[WeekScore]) -> float:
    return sum(s.missed for s in scores) / sum(s.rentals for s in scores)


def drawn_weeks(count: int, block: int = BLOCK, rounds: int = ROUNDS) -> np.ndarray:
    """Week positions for each round, drawn in runs of `block` because neighbouring weeks are alike."""
    starts = np.random.default_rng(0).integers(count, size=(rounds, -(-count // block)))
    return ((starts[:, :, None] + np.arange(block)) % count).reshape(rounds, -1)[:, :count]


def with_range(missed: np.ndarray, rentals: np.ndarray, block: int = BLOCK) -> list[float]:
    """A share of rentals with its 95% range. Pass a difference in misses to compare two policies in pairs."""
    draws = drawn_weeks(len(missed), block)
    low, high = np.quantile(missed[draws].sum(axis=1) / rentals[draws].sum(axis=1), [0.025, 0.975])
    return [round(float(v), 5) for v in (missed.sum() / rentals.sum(), low, high)]
