"""Model versions as files: save, promote, roll back. Copyright (c) 2026 Mohammed Aflah. MIT Licence."""

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

from .model import Model


class BadModel(ValueError):
    """A model file is missing, altered or unreadable, so it must not serve."""


@dataclass(frozen=True)
class Version:
    """A model that passed its hash check, with the card that says where it came from."""

    number: int
    model: Model
    card: dict


def write(path: Path, content: bytes) -> None:
    """Replace the file in one move, so a reader never sees half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    waiting = path.with_suffix(".part")
    waiting.write_bytes(content)
    os.replace(waiting, path)


def to_json(content: dict) -> bytes:
    return (json.dumps(content, indent=2, allow_nan=False) + "\n").encode()


class Registry:
    """`live.json` holds the line of promoted versions, the last one live, and a log of every decision."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.pointer = folder / "live.json"

    def state(self) -> dict:
        if not self.pointer.exists():
            return {"line": [], "log": []}
        return json.loads(self.pointer.read_text(encoding="utf-8"))

    def _folder(self, number: int) -> Path:
        return self.folder / "versions" / f"{number:04d}"

    def live_number(self) -> int | None:
        line = self.state()["line"]
        return line[-1] if line else None

    def live_since(self) -> int:
        """The week the live version took over."""
        return next(entry["week"] for entry in reversed(self.state()["log"]) if entry["action"] != "refused")

    def save(self, model: Model, card: dict) -> int:
        """Store a new version. It does not serve until it is promoted."""
        saved = self.folder / "versions"
        number = max((int(path.name) for path in saved.glob("[0-9]*")), default=0) + 1
        content = model.to_bytes()
        card = {**card, "version": number, "model_sha256": hashlib.sha256(content).hexdigest()}
        write(self._folder(number) / "model.json", content)
        write(self._folder(number) / "card.json", to_json(card))
        return number

    def load(self, number: int) -> Version:
        """Read one version, but only when its bytes match the hash on its card."""
        folder = self._folder(number)
        try:
            card = json.loads((folder / "card.json").read_text(encoding="utf-8"))
            content = (folder / "model.json").read_bytes()
            if hashlib.sha256(content).hexdigest() != card["model_sha256"]:
                raise BadModel(f"Version {number} does not match the hash on its card")
            return Version(number, Model.from_bytes(content), card)
        except BadModel:
            raise
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            raise BadModel(f"Version {number} cannot be read") from error

    def live(self) -> Version:
        number = self.live_number()
        if number is None:
            raise BadModel("No version has been promoted yet")
        return self.load(number)

    def _record(self, line: list[int], week: int, action: str, version: int, why: str) -> None:
        entry = {"week": week, "action": action, "version": version, "why": why}
        write(self.pointer, to_json({"line": line, "log": [*self.state()["log"], entry]}))

    def promote(self, number: int, week: int, why: str) -> None:
        self.load(number)
        self._record([*self.state()["line"], number], week, "promoted", number, why)

    def refuse(self, number: int, week: int, why: str) -> None:
        self._record(self.state()["line"], week, "refused", number, why)

    def roll_back(self) -> int:
        """Return to the version that was live before this one. It is checked first."""
        state = self.state()
        if len(state["line"]) < 2:
            raise ValueError("There is no earlier version to go back to")
        *line, dropped = state["line"]
        self.load(line[-1])
        self._record(line, state["log"][-1]["week"], "rolled back", line[-1], f"replaces version {dropped}")
        return line[-1]
