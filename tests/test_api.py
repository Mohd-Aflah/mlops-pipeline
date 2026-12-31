import time

import pytest
from conftest import grow
from fastapi.testclient import TestClient

from bikeops.api import create_app
from bikeops.data import weeks_between
from bikeops.pipeline import run_week
from bikeops.registry import BadModel, Registry
from bikeops.replay import ON_ALARM, UNTESTED

GOOD = {"at": "2011-05-16T08:00", "weather": "clear", "temp_c": 15, "humidity": 60, "wind_kmh": 10}


@pytest.fixture
def registry(table, plan, tmp_path) -> Registry:
    """One live version. `second` adds another."""
    made = Registry(tmp_path)
    run_week(made, table, 19, plan, UNTESTED)
    return made


def second(registry, table, plan):
    registry.promote(registry.save(registry.live().model, registry.load(1).card), 20, "better")


@pytest.fixture
def client(registry):
    with TestClient(create_app(registry.folder, refresh_seconds=0.02)) as made:
        yield made


def soon(check) -> bool:
    """Whether something becomes true within two seconds."""
    for _ in range(100):
        if check():
            return True
        time.sleep(0.02)
    return False


def test_forecast_matches_the_training_code(client, registry, table):
    row = weeks_between(table, 20, 20).iloc[[8]]
    asked = {**GOOD, "at": row["at"].iloc[0].isoformat()} | {
        name: float(row[name].iloc[0]) for name in ("temp_c", "humidity", "wind_kmh")
    }
    asked["weather"] = {1: "clear", 3: "light rain or snow"}[int(row["weather"].iloc[0])]
    answer = client.post("/predict", json=asked)
    assert answer.status_code == 200
    assert answer.json()["rentals"] == round(float(registry.live().model.predict(row)[0]))
    assert answer.json()["version"] == 1


@pytest.mark.parametrize(
    ("change", "words"),
    [
        ({"temp_c": 44}, "Temperature was between"),
        ({"temp_c": 400}, "less than or equal to 45"),
        ({"humidity": 5}, "Humidity was between"),
        ({"at": "2013-01-01T08:00"}, "This version answers for 2011-01-03 to"),
        ({"at": "2010-01-01T08:00"}, "This version answers for"),
        ({"at": "2011-05-16T08:00Z"}, "without a time zone"),
        ({"at": "breakfast"}, "valid datetime"),
        ({"weather": "sunny"}, "Input should be 'clear'"),
        ({"rentals": 5}, "Extra inputs are not permitted"),
    ],
)
def test_bad_questions_get_a_clear_answer(client, change, words):
    answer = client.post("/predict", json=GOOD | change)
    assert answer.status_code == 422 and words in answer.text


def test_the_service_follows_a_promotion_and_a_rollback(client, registry, table, plan):
    second(registry, table, plan)
    assert soon(lambda: client.get("/health").json()["version"] == 2)
    assert client.get("/model").json()["version"] == 2
    registry.roll_back()
    assert soon(lambda: client.get("/health").json()["version"] == 1)


@pytest.mark.parametrize("name", ["versions/0002/model.json", "versions/0002/card.json", "live.json"])
def test_a_bad_file_leaves_the_old_version_serving(client, registry, table, plan, name):
    before = client.post("/predict", json=GOOD).json()
    number = registry.save(registry.live().model, registry.load(1).card)
    (registry.folder / name).write_bytes(b"{broken")
    if name != "live.json":
        pointer = registry.pointer.read_text().replace('"line": [\n    1\n  ]', f'"line": [1, {number}]')
        registry.pointer.write_text(pointer)
    assert soon(lambda: client.get("/health").json()["problem"])
    assert client.post("/predict", json=GOOD).json() == before
    metrics = client.get("/metrics").text
    assert "bikeops_model_version 1.0" in metrics
    assert "bikeops_model_load_failures_total" in metrics


@pytest.mark.parametrize("named", ['"x"', "[2]"])
def test_a_pointer_that_names_no_number_does_not_end_the_watch(client, registry, table, plan, named):
    good = registry.pointer.read_text()
    registry.pointer.write_text(f'{{"line": [{named}], "log": []}}')
    assert soon(lambda: client.get("/health").json()["problem"])
    registry.pointer.write_text(good)
    second(registry, table, plan)
    assert soon(lambda: client.get("/health").json()["version"] == 2)
    assert client.get("/health").json()["problem"] is None


def test_the_service_will_not_start_without_a_good_model(registry):
    (registry.folder / "versions/0001/model.json").write_bytes(b"{}")
    with pytest.raises(BadModel, match="does not match"):
        create_app(registry.folder)


def test_metrics_count_requests_by_known_path_only(client):
    client.post("/predict", json=GOOD)
    client.post("/predict", json=GOOD | {"temp_c": 400})
    client.get("/wp-admin/one")
    client.get("/wp-admin/two")
    text = client.get("/metrics").text
    assert 'bikeops_requests_total{path="/predict",status="200"} 1.0' in text
    assert 'bikeops_requests_total{path="/predict",status="422"} 1.0' in text
    assert 'bikeops_requests_total{path="other",status="404"} 2.0' in text
    assert 'bikeops_request_seconds_count{path="/predict"} 2.0' in text
    assert "wp-admin" not in text


def test_growth_reaches_the_service(table, plan, tmp_path):
    """The whole life in one go: train, serve, the city grows, the alarm rings, a new version serves."""
    busy, registry = grow(table, 14, 1.5), Registry(tmp_path)
    run_week(registry, busy, 12, plan, ON_ALARM)
    with TestClient(create_app(tmp_path, refresh_seconds=0.02)) as client:
        before = client.post("/predict", json=GOOD).json()["rentals"]
        for week in range(13, 21):
            run_week(registry, busy, week, plan, ON_ALARM)
        assert soon(lambda: client.get("/health").json()["version"] > 1)
        assert client.post("/predict", json=GOOD).json()["rentals"] > before * 1.2
