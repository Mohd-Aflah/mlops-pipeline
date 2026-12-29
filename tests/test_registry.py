import hashlib
import json

import pytest

from bikeops.model import Model, input_names
from bikeops.registry import BadModel, Registry


def model(base: float) -> Model:
    return Model(dict.fromkeys(input_names(), 0.0) | {"base: base": base})


@pytest.fixture
def registry(tmp_path) -> Registry:
    """Three versions: 1 and 3 were promoted, 2 was refused."""
    made = Registry(tmp_path)
    for base in (1.0, 2.0, 3.0):
        made.save(model(base), {"note": "test"})
    made.promote(1, 60, "first version")
    made.refuse(2, 64, "no better")
    made.promote(3, 68, "better")
    return made


def test_the_last_promoted_version_is_live(registry):
    assert registry.live().model == model(3.0)
    assert registry.live_since() == 68
    assert [entry["action"] for entry in registry.state()["log"]] == ["promoted", "refused", "promoted"]


def test_rollback_returns_to_the_version_before(registry):
    assert registry.roll_back() == 1
    assert registry.live().model == model(1.0)
    assert registry.state()["log"][-1]["why"] == "replaces version 3"
    with pytest.raises(ValueError, match="no earlier version"):
        registry.roll_back()


def test_a_new_version_after_a_rollback_gets_a_new_number(registry):
    registry.roll_back()
    number = registry.save(model(4.0), {})
    registry.promote(number, 72, "better")
    assert number == 4 and registry.state()["line"] == [1, 4]


def damage(registry, number, name, content):
    (registry.folder / "versions" / f"{number:04d}" / name).write_bytes(content)


def test_an_altered_model_is_neither_loaded_nor_promoted(registry):
    damage(registry, 2, "model.json", model(9.0).to_bytes())
    with pytest.raises(BadModel, match="does not match the hash"):
        registry.promote(2, 72, "by hand")
    assert registry.live_number() == 3


def test_rollback_to_a_damaged_version_changes_nothing(registry):
    damage(registry, 1, "card.json", b"{")
    with pytest.raises(BadModel, match="cannot be read"):
        registry.roll_back()
    assert registry.live_number() == 3


def test_an_empty_registry_has_nothing_to_serve(tmp_path):
    with pytest.raises(BadModel, match="No version has been promoted"):
        Registry(tmp_path).live()


def test_the_card_names_the_exact_file(registry):
    folder = registry.folder / "versions" / "0003"
    card = json.loads((folder / "card.json").read_text())
    assert card["model_sha256"] == hashlib.sha256((folder / "model.json").read_bytes()).hexdigest()
