"""The rentals model: a Poisson regression kept as readable JSON. Copyright (c) 2026 Mohammed Aflah. MIT."""

import json
from dataclasses import dataclass

import numpy as np
import pandas as pd

TEMPERATURES = [-5, 0, 5, 10, 15, 20, 25, 30, 36]
HUMIDITIES = [20, 40, 60, 80, 100]
DAY_PARTS = {"night": 0, "morning": 6, "midday": 10, "evening": 16, "late": 20}
USUAL_HUMIDITY = 63
LEAST_HOURS = 24 * 7 * 8
MOST_STEPS = 50


@dataclass(frozen=True)
class Settings:
    """`half_life` is in weeks: a week this old counts half as much as the newest. 0 counts all the same."""

    half_life: int = 8
    shrink: float = 1e-5


def between(values: np.ndarray, points: list[int]) -> np.ndarray:
    """One column per point, so the fitted curve is straight between points and flat outside them."""
    return np.column_stack([np.interp(values, points, row) for row in np.eye(len(points))])


def one_hot(values: np.ndarray, size: int) -> np.ndarray:
    return (values[:, None] == np.arange(size)).astype(float)


def inputs(table: pd.DataFrame) -> tuple[list[str], np.ndarray]:
    """Named model inputs. Training and the live service both call this, so the two cannot differ.

    There is no date or month: with one year of history, a model cannot tell a season from growth.
    """
    hour = table["at"].dt.hour.to_numpy()
    weekday = table["at"].dt.day_of_week.to_numpy()
    holiday = table["holiday"].to_numpy() == 1
    working = (weekday < 5) & ~holiday
    wet = table["weather"].to_numpy() >= 3
    temperature = table["temp_c"].to_numpy(float)
    warmth = ((temperature - 15) / 15)[:, None]
    part = one_hot(np.digitize(hour, list(DAY_PARTS.values())[1:]), len(DAY_PARTS))
    humidity = table["humidity"].fillna(USUAL_HUMIDITY).to_numpy(float)
    blocks = {
        "base": (["base"], np.ones((len(table), 1))),
        "hour, day off": (range(24), one_hot(hour, 24) * ~working[:, None]),
        "hour, working day": (range(24), one_hot(hour, 24) * working[:, None]),
        "hour of the week": (range(168), one_hot(weekday * 24 + hour, 168)),
        "weekday": (range(7), one_hot(weekday, 7)),
        "holiday": (["yes"], holiday[:, None]),
        "mist": (["yes"], (table["weather"].to_numpy() == 2)[:, None]),
        "wet": (DAY_PARTS, part * wet[:, None]),
        "temperature": (TEMPERATURES, between(temperature, TEMPERATURES)),
        "warmth": (DAY_PARTS, part * warmth),
        "warmth, working day": (DAY_PARTS, part * warmth * working[:, None]),
        "humidity": (HUMIDITIES, between(humidity, HUMIDITIES)),
        "wind": (["per 20 km/h"], (table["wind_kmh"].to_numpy(float) / 20)[:, None]),
    }
    names = [f"{block}: {label}" for block, (labels, _) in blocks.items() for label in labels]
    return names, np.column_stack([columns for _, columns in blocks.values()]).astype(float)


def input_names() -> list[str]:
    row = {
        "at": pd.Timestamp("2011-01-03"),
        "holiday": 0,
        "weather": 1,
        "temp_c": 0,
        "humidity": 50,
        "wind_kmh": 0,
    }
    return inputs(pd.DataFrame([row]))[0]


@dataclass(frozen=True)
class Model:
    """Weights by input name. Rentals are exp(weights x inputs)."""

    weights: dict[str, float]

    def predict(self, table: pd.DataFrame) -> np.ndarray:
        names, columns = inputs(table)
        return np.exp(columns @ np.array([self.weights[name] for name in names]))

    def to_bytes(self) -> bytes:
        return (json.dumps({"weights": self.weights}, indent=1) + "\n").encode()

    @staticmethod
    def from_bytes(content: bytes) -> "Model":
        """Plain numbers only, so reading a model file can never run code. Any odd content is refused."""
        weights = json.loads(content)["weights"]
        if list(weights) != input_names():
            raise ValueError("The model file was made for other inputs")
        if not all(isinstance(w, float) and np.isfinite(w) for w in weights.values()):
            raise ValueError("The model file holds something other than numbers")
        return Model(weights)


def train(table: pd.DataFrame, settings: Settings, centre: int | None = None) -> Model:
    """Newton steps on the weighted Poisson loss. The same rows and settings always give the same model.

    Weeks count less the further they are from `centre`, which is the newest week unless given.
    """
    if len(table) < LEAST_HOURS:
        raise ValueError(f"{len(table)} hours are too few to train on. At least {LEAST_HOURS} are needed")
    names, columns = inputs(table)
    rentals = table["rentals"].to_numpy(float)
    age = (table["week"] - (centre or table["week"].max())).abs().to_numpy(float)
    share = 0.5 ** (age / settings.half_life) if settings.half_life else np.ones(len(table))
    share = share / (share @ rentals)
    pull = np.full(len(names), settings.shrink)
    pull[0] = 0
    weights = np.zeros(len(names))
    weights[0] = np.log(rentals.mean())
    for _ in range(MOST_STEPS):
        expected = np.exp(columns @ weights)
        slope = columns.T @ (share * (expected - rentals)) + pull * weights
        scaled = columns * np.sqrt(share * expected)[:, None]
        curve = scaled.T @ scaled + np.diag(pull)
        step = np.linalg.solve(curve, slope)
        weights -= step
        if np.abs(step).max() < 1e-9:
            # Rounding hides the last digits, which differ between processors, so the file is the same.
            return Model(dict(zip(names, np.round(weights, 6).tolist(), strict=True)))
    raise ValueError("Training did not settle, so there is no model to use")
