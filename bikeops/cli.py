"""The command line. Copyright (c) 2026 Mohammed Aflah. MIT Licence."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from . import replay, speed
from .alarm import Alarm
from .data import SHA256, load
from .model import Settings
from .pipeline import Plan, monday, run_week, week_of
from .registry import Registry, to_json, write

DATA = Path("data/bike-sharing.zip")
REGISTRY = Path("registry")
RESULTS = Path("results")
PAGE_FILE = Path("web/public/report.json")
PARTS = ("data", "tuning", "replay", "speed")


def read_result(name: str) -> dict:
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def chosen_plan() -> Plan:
    """The settings picked on 2011 and saved by `tune`."""
    chosen = read_result("tuning")["chosen"]
    return Plan(Settings(**chosen["settings"]), chosen["test_weeks"], Alarm(**chosen["alarm"]))


def check(_: argparse.Namespace) -> None:
    table, checks = load(DATA)
    for c in checks:
        print(f"{'ok     ' if c.passed else 'warning'} {c.name}: {c.found}")
    write(
        RESULTS / "data.json",
        to_json({"sha256": SHA256, "hours": len(table), "checks": [asdict(c) for c in checks]}),
    )


def tune(_: argparse.Namespace) -> None:
    result = replay.tune(load(DATA)[0])
    write(RESULTS / "tuning.json", to_json(result))
    print("Chosen on 2011:", result["chosen"])


def measure_policies(_: argparse.Namespace) -> None:
    result = replay.replay(load(DATA)[0], chosen_plan(), read_result("tuning")["chosen"]["level"])
    write(RESULTS / "replay.json", to_json(result))
    for name, (error, low, high) in result["errors"].items():
        print(f"{name}: {error:.1%} ({low:.1%} to {high:.1%})")


def run(args: argparse.Namespace) -> None:
    """One scheduled run, as on the Monday of the given week."""
    registry = Registry(REGISTRY)
    known = len(registry.state()["log"])
    week = week_of(args.week)
    cause = run_week(registry, load(DATA)[0], week, chosen_plan(), replay.ON_ALARM)
    print(f"Week of {monday(week)}. Alarm: {cause or 'quiet'}")
    show(registry.state()["log"][known:])


def show(log: list[dict]) -> None:
    for entry in log:
        print(f"{monday(entry['week'])} version {entry['version']} {entry['action']}: {entry['why']}")


def status(_: argparse.Namespace) -> None:
    registry = Registry(REGISTRY)
    print("Live version:", registry.live().number)
    show(registry.state()["log"])


def roll_back(_: argparse.Namespace) -> None:
    print("Live version:", Registry(REGISTRY).roll_back())


def serve(args: argparse.Namespace) -> None:
    import uvicorn

    from .api import create_app

    uvicorn.run(create_app(REGISTRY), host=args.host, port=args.port, access_log=False)


def time_service(args: argparse.Namespace) -> None:
    result = speed.measure(args.port, args.requests) | {"image_bytes": args.image_bytes}
    write(RESULTS / "speed.json", to_json(result))
    print(result)


def export(_: argparse.Namespace) -> None:
    write(PAGE_FILE, to_json({name: read_result(name) for name in PARTS}))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bikeops", description="Run the life of a bike rental model.")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name: str, action, about: str) -> argparse.ArgumentParser:
        added = commands.add_parser(name, help=about)
        added.set_defaults(action=action)
        return added

    command("check", check, "download the data and check it")
    command("tune", tune, "choose every setting on 2011")
    command("replay", measure_policies, "replay 2012 and compare the policies")
    running = command("run", run, "one scheduled run: watch, retrain if needed, test, promote")
    running.add_argument("--week", default="2012-01-02", help="any date in the week to run for")
    command("status", status, "show the live version and every decision")
    command("rollback", roll_back, "go back to the version that was live before")
    serving = command("serve", serve, "start the forecast service")
    serving.add_argument("--host", default="127.0.0.1")
    serving.add_argument("--port", type=int, default=8000)
    timing = command("speed", time_service, "time a running service")
    timing.add_argument("--port", type=int, default=8000)
    timing.add_argument("--requests", type=int, default=2000)
    timing.add_argument("--image-bytes", type=int, help="unpacked size of its container, to save with it")
    command("export", export, "join the results into one file for the page")
    args = parser.parse_args(argv)
    try:
        args.action(args)
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
