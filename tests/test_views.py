"""Unit tests for adding, replacing and removing single views."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.dashboard_bridge.views import (
    ViewError,
    find_view,
    remove_view,
    upsert_view,
    view_path,
)

CONFIG: dict[str, Any] = {
    "title": "Hemma",
    "views": [
        {"title": "Hem", "path": "hem"},
        {"title": "Garaget", "path": "garaget"},
        {"title": "No path"},
    ],
}


def paths(config: dict[str, Any]) -> list[str | None]:
    return [view.get("path") for view in config["views"]]


def test_find_view() -> None:
    assert find_view(CONFIG, "garaget") == 1
    assert find_view(CONFIG, "energi") is None


def test_add_last_by_default() -> None:
    change = upsert_view(CONFIG, {"path": "energi", "title": "Energi"})
    assert paths(change.config) == ["hem", "garaget", None, "energi"]
    assert change.index == 3
    assert change.replaced is False
    assert change.config["title"] == "Hemma"
    # The original is not changed.
    assert len(CONFIG["views"]) == 3


@pytest.mark.parametrize(("position", "index"), [(0, 0), (1, 1), (99, 3)])
def test_add_at_position(position: int, index: int) -> None:
    change = upsert_view(CONFIG, {"path": "energi"}, position)
    assert change.index == index
    assert change.config["views"][index] == {"path": "energi"}


def test_replace_keeps_place() -> None:
    change = upsert_view(CONFIG, {"path": "hem", "title": "Ny"})
    assert change.replaced is True
    assert change.index == 0
    assert change.config["views"][0] == {"path": "hem", "title": "Ny"}
    assert len(change.config["views"]) == 3


def test_replace_and_move() -> None:
    change = upsert_view(CONFIG, {"path": "hem", "title": "Ny"}, 1)
    assert change.replaced is True
    assert paths(change.config) == ["garaget", "hem", None]


def test_remove() -> None:
    change = remove_view(CONFIG, "garaget")
    assert paths(change.config) == ["hem", None]
    assert change.index == 1


def test_remove_last_view_refused() -> None:
    with pytest.raises(ViewError, match="at least one"):
        remove_view({"views": [{"path": "only"}]}, "only")


def test_remove_missing() -> None:
    with pytest.raises(ViewError, match="no view"):
        remove_view(CONFIG, "energi")


@pytest.mark.parametrize("view", [[], {"title": "x"}, {"path": " "}, {"path": 3}])
def test_view_needs_path(view: Any) -> None:
    with pytest.raises(ViewError):
        view_path(view)


def test_config_without_views() -> None:
    with pytest.raises(ViewError, match="no list of views"):
        upsert_view({"strategy": {}}, {"path": "energi"})
