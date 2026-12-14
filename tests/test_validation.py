"""Unit tests for config validation."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.dashboard_bridge import bridge
from custom_components.dashboard_bridge.bridge import validate_config
from custom_components.dashboard_bridge.errors import InvalidConfigError


@pytest.mark.parametrize(
    "config",
    [
        {"views": []},
        {"views": [{"title": "A", "cards": []}]},
        {"strategy": {"type": "original-states"}},
    ],
)
def test_valid(config: dict[str, Any]) -> None:
    assert validate_config(config) is config


@pytest.mark.parametrize(
    "config",
    [
        [],
        "views",
        {},
        {"views": {}},
        {"views": ["not a view"]},
        {"strategy": "x"},
        {"views": [], "bad": {1, 2}},
    ],
)
def test_invalid(config: Any) -> None:
    with pytest.raises(InvalidConfigError):
        validate_config(config)


def test_too_large(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bridge, "MAX_CONFIG_BYTES", 10)
    with pytest.raises(InvalidConfigError):
        validate_config({"views": [{"title": "much too long"}]})
