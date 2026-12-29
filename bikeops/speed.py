"""Times the running service over real HTTP. Copyright (c) 2026 Mohammed Aflah. MIT Licence."""

import http.client
import json
import platform
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HOST = "127.0.0.1"
WARM_UP = 100
QUESTION = {"weather": "clear", "temp_c": 18.0, "humidity": 55.0, "wind_kmh": 12.0}


def ask(port: int, count: int) -> list[float]:
    """Seconds taken by each of `count` forecasts, one after another on one connection."""
    connection = http.client.HTTPConnection(HOST, port, timeout=10)
    taken = []
    for i in range(count):
        body = json.dumps({**QUESTION, "at": f"2012-03-{1 + i % 4:02d}T{i % 24:02d}:00"})
        started = time.perf_counter()
        connection.request("POST", "/predict", body, {"Content-Type": "application/json"})
        answer = connection.getresponse()
        answer.read()
        taken.append(time.perf_counter() - started)
        if answer.status != 200:
            raise ValueError(f"The service answered {answer.status}")
    connection.close()
    return taken


def processor() -> str:
    info = Path("/proc/cpuinfo")
    if not info.exists():
        return platform.processor()
    lines = info.read_text(encoding="utf-8").splitlines()
    return next(line.split(":")[1].strip() for line in lines if line.startswith("model name"))


def summary(taken: list[float], callers: int, seconds: float) -> dict:
    milliseconds = np.array(taken) * 1000
    found = {f"p{q}_ms": round(float(np.percentile(milliseconds, q)), 2) for q in (50, 95, 99)}
    return {"callers": callers, "requests": len(taken), "per_second": round(len(taken) / seconds), **found}


def measure(port: int, requests: int) -> dict:
    ask(port, WARM_UP)
    results = []
    for callers in (1, 8):
        started = time.perf_counter()
        with ThreadPoolExecutor(callers) as pool:
            batches = list(pool.map(ask, [port] * callers, [requests // callers] * callers))
        taken = [second for batch in batches for second in batch]
        results.append(summary(taken, callers, time.perf_counter() - started))
    return {"processor": processor(), "results": results}
