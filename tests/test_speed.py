from bikeops.speed import summary


def test_times_are_told_in_milliseconds_and_as_forecasts_a_second():
    found = summary([0.001, 0.002, 0.003, 0.004], callers=2, seconds=0.5)
    assert found == {
        "callers": 2,
        "requests": 4,
        "per_second": 8,
        "p50_ms": 2.5,
        "p95_ms": 3.85,
        "p99_ms": 3.97,
    }


def test_one_slow_answer_shows_in_the_99_but_not_in_the_half():
    found = summary([0.002] * 99 + [0.5], callers=1, seconds=1)
    assert found["p50_ms"] == found["p95_ms"] == 2 and found["p99_ms"] > 2
