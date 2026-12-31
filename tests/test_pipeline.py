import numpy as np
import pytest
from conftest import grow

from bikeops import pipeline
from bikeops.data import weeks_between
from bikeops.model import Model
from bikeops.pipeline import Policy, code_commit, monday, run_week, week_of
from bikeops.registry import Registry
from bikeops.replay import MONTHLY, NEVER, ON_ALARM, UNTESTED, follow, last_week
from bikeops.scores import score

WEEKS = (12, 20)


def actions(run: dict) -> list[tuple]:
    return [(entry["week"], entry["action"]) for entry in run["log"]]


def test_a_steady_city_never_rings_the_alarm(table, plan):
    run = follow(table, WEEKS, plan, ON_ALARM)
    assert run["alarms"] == [] and set(run["versions"]) == {1}


def test_growth_rings_the_alarm_and_a_new_version_takes_over(table, plan):
    run = follow(grow(table, 14, 1.5), WEEKS, plan, ON_ALARM)
    # Growth starts in week 14 and is known on the Monday after. Then a version that has seen it can win.
    assert run["alarms"][0]["week"] == monday(15) and "above forecast" in run["alarms"][0]["cause"]
    assert (16, "promoted") in actions(run)
    never = follow(grow(table, 14, 1.5), WEEKS, plan, NEVER)
    assert run["scores"][-1].error < never["scores"][-1].error / 2


def test_a_version_that_is_no_better_is_refused_but_kept(table, plan):
    run = follow(table, WEEKS, plan, MONTHLY)
    assert actions(run) == [(12, "promoted"), (16, "refused"), (20, "refused")]
    assert set(run["versions"]) == {1}


def test_without_the_test_every_new_version_goes_live(table, plan):
    assert actions(follow(table, WEEKS, plan, UNTESTED)) == [
        (12, "promoted"),
        (16, "promoted"),
        (20, "promoted"),
    ]


@pytest.mark.parametrize(
    "policy", [NEVER, MONTHLY, ON_ALARM, UNTESTED, Policy("both", every=4, on_alarm=True)]
)
def test_the_future_never_changes_an_earlier_forecast(table, plan, policy):
    known = grow(table, 13, 1.4)
    changed = known.assign(
        rentals=np.where(known["week"] >= 17, 999, known["rentals"]),
        temp_c=np.where(known["week"] >= 18, 0, known["temp_c"]),
    )
    before, after = (follow(t, (12, 17), plan, policy, level=2) for t in (known, changed))
    assert [s.predicted for s in before["scores"]] == [s.predicted for s in after["scores"]]
    assert before["log"] == after["log"]


def test_the_newest_week_is_kept_for_the_test(table, plan, tmp_path):
    registry = Registry(tmp_path)
    run_week(registry, table, 12, plan, NEVER)
    card = registry.live().card
    assert card["trained_through"] == str(weeks_between(table, 10, 10)["at"].iloc[-1])
    assert card["test"]["weeks"] == [monday(11)]
    assert card["settings"] == {"half_life": 4, "shrink": 1e-5}
    assert len(card["data_sha256"]) == 64 and card["code_commit"]


def test_correcting_the_total_keeps_up_without_a_new_version(table, plan):
    busy = grow(table, 14, 1.5)
    fixed, never = (follow(busy, WEEKS, plan, NEVER, level) for level in (2, 0))
    assert set(fixed["versions"]) == {1}
    assert fixed["scores"][-1].error < never["scores"][-1].error / 2
    assert len(fixed["alarms"]) < len(never["alarms"])


def test_a_run_without_last_weeks_data_stops(table, plan, tmp_path):
    with pytest.raises(ValueError, match="no data for the week before 2011-04-18"):
        run_week(Registry(tmp_path), weeks_between(table, 1, 14), 16, plan, NEVER)


def test_last_week_baseline_falls_back_when_an_hour_is_missing(table):
    at = table["at"].dt
    monday_noon = table[(at.day_of_week == 0) & (at.hour == 12)].set_index("week")["rentals"]
    noon_only = table[(table["week"] < 12) | ((at.day_of_week == 0) & (at.hour == 12))]
    whole, gap = (
        last_week(t, (12, 12))[0] for t in (noon_only, noon_only.drop(index=noon_only.index[10 * 168 + 12]))
    )
    assert whole.predicted == monday_noon[11] and gap.predicted == monday_noon[10]


def test_weeks_and_dates_agree():
    assert monday(53) == "2012-01-02"
    assert week_of("2012-01-02") == week_of("2012-01-08") == 53
    assert week_of("2012-01-01") == 52


def test_the_commit_can_be_passed_in(monkeypatch):
    code_commit.cache_clear()
    monkeypatch.setenv("CODE_COMMIT", "abc123")
    assert code_commit() == "abc123"
    code_commit.cache_clear()


def test_a_new_version_must_cut_the_error_by_two_in_a_hundred(table, plan, tmp_path, monkeypatch):
    busy, registry = grow(table, 14, 1.1), Registry(tmp_path)
    run_week(registry, busy, 12, plan, NEVER)
    live, test_week = registry.live().model, weeks_between(busy, 15, 15)

    def raised(by: float) -> Model:
        """The live model with every forecast a little higher, as the busier city needs."""
        return Model(live.weights | {"base: base": live.weights["base: base"] + by})

    def error(by: float) -> float:
        return score(test_week, raised(by).predict(test_week)).error

    steps = [step / 1000 for step in range(1, 100)]
    slightly = next(by for by in steps if error(0) * 0.98 < error(by) < error(0))
    clearly = next(by for by in steps if error(by) <= error(0) * 0.98)
    for by, action in ((slightly, "refused"), (clearly, "promoted")):
        monkeypatch.setattr(pipeline, "train", lambda *_, by=by: raised(by))
        pipeline.retrain(registry, weeks_between(busy, 1, 15), 16, plan, gate=True, why="scheduled")
        assert registry.state()["log"][-1]["action"] == action
    assert registry.state()["line"] == [1, 3]
    assert registry.load(3).card["test"] == {
        "weeks": [monday(15)],
        "error": round(error(clearly), 4),
        "live_error": round(error(0), 4),
    }
    told = registry.state()["log"][-1]["why"]
    assert told == f"scheduled, error {error(clearly):.1%} against {error(0):.1%}"


def test_a_version_is_judged_only_on_the_weeks_since_it_took_over(table, plan, tmp_path):
    registry = Registry(tmp_path)
    for week in (12, 16):
        run_week(registry, table, week, plan, UNTESTED)
    assert registry.live_number() == 2 and registry.live_since() == 16
    found = pipeline.scores_since_live(registry, table, 18)
    assert [s.week for s in found] == [16, 17]
    week = weeks_between(table, 17, 17)
    assert found[1] == score(week, registry.live().model.predict(week))
    assert pipeline.scores_since_live(registry, table, 16) == []
