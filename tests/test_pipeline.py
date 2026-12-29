import numpy as np
import pytest
from conftest import grow

from bikeops.data import weeks_between
from bikeops.pipeline import Policy, code_commit, monday, run_week, week_of
from bikeops.registry import Registry
from bikeops.replay import MONTHLY, NEVER, ON_ALARM, UNTESTED, follow, last_week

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
