import json
from dataclasses import asdict

import pytest

from bikeops import cli
from bikeops.data import SHA256, Check
from bikeops.model import Model, input_names
from bikeops.registry import Registry

CHECKS = [
    Check("No empty values", True, "0 empty"),
    Check("No missing hours", False, "5 hours missing, at most 5 in one week", warning=True),
]


@pytest.fixture
def here(tmp_path, monkeypatch, table, plan):
    """The command line with invented records, the settings of the tests, and its own folders."""
    chosen = {"settings": asdict(plan.settings), "test_weeks": plan.test_weeks, "alarm": asdict(plan.alarm)}
    (tmp_path / "results").mkdir()
    (tmp_path / "results" / "tuning.json").write_text(json.dumps({"chosen": chosen | {"level": 2}}))
    monkeypatch.setattr(cli, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(cli, "REGISTRY", tmp_path / "registry")
    monkeypatch.setattr(cli, "PAGE_FILE", tmp_path / "page" / "report.json")
    monkeypatch.setattr(cli, "load", lambda _: (table, CHECKS))
    return tmp_path


def test_the_saved_settings_are_the_plan(here, plan):
    assert cli.chosen_plan() == plan


def test_the_weekly_job_runs_for_any_date_in_the_week(here, capsys):
    assert cli.main(["run", "--week", "2011-03-23"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "Week of 2011-03-21. Alarm: quiet",
        "2011-03-21 version 1 promoted: first version",
    ]
    # A second run in the same week has nothing new to decide, so it shows no decision.
    assert cli.main(["run", "--week", "2011-03-27"]) == 0
    assert capsys.readouterr().out.splitlines() == ["Week of 2011-03-21. Alarm: quiet"]
    assert cli.main(["status"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "Live version: 1",
        "2011-03-21 version 1 promoted: first version",
    ]


def test_rollback_names_the_version_that_is_live_again(here, capsys):
    registry = Registry(cli.REGISTRY)
    for week in (60, 64):
        registry.promote(registry.save(Model(dict.fromkeys(input_names(), 0.0)), {}), week, "by hand")
    assert cli.main(["rollback"]) == 0
    assert capsys.readouterr().out == "Live version: 1\n"
    assert cli.main(["status"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "2012-03-19 version 1 rolled back: replaces version 2"


@pytest.mark.parametrize(
    ("asked", "words"),
    [
        (["rollback"], "There is no earlier version to go back to"),
        (["status"], "No version has been promoted yet"),
        (["run", "--week", "2013-06-03"], "There is no data for the week before 2013-06-03"),
        (["run", "--week", "2011-02-21"], "1008 hours are too few to train on. At least 1344 are needed"),
        (["run", "--week", "someday"], "someday"),
        (["export"], "data.json"),
    ],
)
def test_a_problem_is_said_in_one_line_and_ends_with_2(here, capsys, asked, words):
    assert cli.main(asked) == 2
    said = capsys.readouterr()
    assert words in said.err and len(said.err.splitlines()) == 1 and "Traceback" not in said.err


def test_check_shows_every_check_and_saves_what_it_found(here, capsys, table):
    assert cli.main(["check"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "ok      No empty values: 0 empty",
        "warning No missing hours: 5 hours missing, at most 5 in one week",
    ]
    saved = json.loads((here / "results" / "data.json").read_text())
    assert saved == {"sha256": SHA256, "hours": len(table), "checks": [asdict(check) for check in CHECKS]}


def test_export_joins_the_four_results_for_the_page(here):
    for name in ("data", "replay", "speed"):
        (here / "results" / f"{name}.json").write_text(json.dumps({"made by": name}))
    assert cli.main(["export"]) == 0
    page = json.loads((here / "page" / "report.json").read_text())
    assert list(page) == ["data", "tuning", "replay", "speed"]
    assert page["speed"] == {"made by": "speed"} and page["tuning"]["chosen"]["level"] == 2
