"""The forecast service. Copyright (c) 2026 Mohammed Aflah. MIT Licence."""

import asyncio
import contextlib
import logging
import time
from collections.abc import AsyncIterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal

import pandas as pd
from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
from pydantic import BaseModel, ConfigDict, Field

from .registry import Registry, Version

WEATHER = {"clear": 1, "mist": 2, "light rain or snow": 3, "heavy rain or snow": 4}
NAMES = {"temp_c": "Temperature", "humidity": "Humidity", "wind_kmh": "Wind"}
FRESH_FOR = timedelta(weeks=13)
SECONDS = (0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 1)
log = logging.getLogger("bikeops")


class Hour(BaseModel):
    """One hour to forecast, in Washington local time, with the weather expected then."""

    model_config = ConfigDict(extra="forbid")
    at: Annotated[datetime, Field(examples=["2012-07-04T17:00"])]
    weather: Literal["clear", "mist", "light rain or snow", "heavy rain or snow"] = "clear"
    temp_c: Annotated[float, Field(ge=-30, le=45, examples=[31])]
    humidity: Annotated[float, Field(ge=0, le=100, examples=[55])]
    wind_kmh: Annotated[float, Field(ge=0, le=120, examples=[12])]
    holiday: bool = False


class Forecast(BaseModel):
    at: datetime
    rentals: int
    version: int
    trained_through: datetime


class Meters:
    """What the service counts about itself. Each app has its own set, so tests do not share numbers."""

    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        kept = {"registry": self.registry}
        self.requests = Counter("bikeops_requests", "Requests by path and status", ["path", "status"], **kept)
        self.seconds = Histogram(
            "bikeops_request_seconds", "Time to answer", ["path"], buckets=SECONDS, **kept
        )
        self.version = Gauge("bikeops_model_version", "The version that is serving", **kept)
        self.wanted = Gauge("bikeops_wanted_version", "The version the registry says is live", **kept)
        self.refused = Counter("bikeops_model_load_failures", "Model files refused", **kept)


class Serving:
    """Holds the serving version. A bad new version is refused and the old one stays."""

    def __init__(self, registry: Registry, meters: Meters) -> None:
        self.registry, self.meters = registry, meters
        self.problem: str | None = None
        self.version: Version = registry.live()
        self._show(self.version.number)

    def _show(self, wanted: int | None) -> None:
        # A damaged pointer can name anything. Only a number can be shown, and an error here would end the watch.
        self.meters.wanted.set(wanted if isinstance(wanted, int | float) else 0)
        self.meters.version.set(self.version.number)

    def refresh(self) -> None:
        """Follow the registry. A new version is fully loaded and checked before the old one is let go."""
        wanted = None
        try:
            wanted = self.registry.live_number()
            if wanted != self.version.number:
                self.version = self.registry.live()
                log.warning("Now serving version %s", self.version.number)
            self.problem = None
        except (OSError, ValueError, KeyError, TypeError) as error:
            self.meters.refused.inc()
            if self.problem is None:
                log.warning("Still serving version %s: %s", self.version.number, error)
            self.problem = f"The registry's live version ({wanted or 'unreadable'}) could not be loaded"
        self._show(wanted)


def outside(hour: Hour, card: dict) -> list[str]:
    """What this version never saw in training, in words. An answer there would be a guess."""
    trained = datetime.fromisoformat(card["trained_through"])
    found = []
    if hour.at.tzinfo is not None:
        found.append("Give the hour in Washington local time, without a time zone")
    elif not datetime.fromisoformat(card["trained_from"]) <= hour.at <= trained + FRESH_FOR:
        found.append(
            f"This version answers for {card['trained_from'][:10]} to {(trained + FRESH_FOR).date()}"
        )
    for name, (low, high) in card["seen"].items():
        if not low <= getattr(hour, name) <= high:
            found.append(f"{NAMES[name]} was between {low:g} and {high:g} in training")
    return found


def as_table(hour: Hour) -> pd.DataFrame:
    row = {**hour.model_dump(exclude={"weather", "holiday"}), "weather": WEATHER[hour.weather]}
    return pd.DataFrame([{**row, "holiday": int(hour.holiday)}])


def create_app(folder: Path, refresh_seconds: float = 5) -> FastAPI:
    """Refuses to start without a good live version. After that it follows the registry on its own."""
    meters = Meters()
    serving = Serving(Registry(folder), meters)

    async def follow_registry() -> None:
        while True:
            await asyncio.sleep(refresh_seconds)
            await asyncio.to_thread(serving.refresh)

    @contextlib.asynccontextmanager
    async def running(_: FastAPI) -> AsyncIterator[None]:
        task = asyncio.create_task(follow_registry())
        yield
        task.cancel()

    app = FastAPI(title="Bike rental forecasts", version="1.0.0", lifespan=running)

    @app.middleware("http")
    async def measure(request: Request, answer) -> Response:
        started = time.perf_counter()
        status = 500
        try:
            response = await answer(request)
            status = response.status_code
            return response
        finally:
            # Only known paths become labels, so a scanner cannot fill the memory with made-up ones.
            route = request.scope.get("route")
            path = route.path if route else "other"
            meters.requests.labels(path, status).inc()
            meters.seconds.labels(path).observe(time.perf_counter() - started)

    @app.post("/predict")
    def predict(hour: Hour) -> Forecast:
        version = serving.version
        if problems := outside(hour, version.card):
            raise HTTPException(422, ". ".join(problems))
        rentals = round(float(version.model.predict(as_table(hour))[0]))
        trained = version.card["trained_through"]
        return Forecast(at=hour.at, rentals=rentals, version=version.number, trained_through=trained)

    @app.get("/health")
    def health() -> dict:
        """Up as long as it can answer. `problem` tells a person that the newest version was refused."""
        return {"status": "ok", "version": serving.version.number, "problem": serving.problem}

    @app.get("/model")
    def model_card() -> dict:
        return serving.version.card

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(meters.registry), media_type=CONTENT_TYPE_LATEST)

    return app
