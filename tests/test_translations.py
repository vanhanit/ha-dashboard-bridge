"""Tests that every error and action has its texts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from custom_components.dashboard_bridge import errors
from custom_components.dashboard_bridge.services import HANDLERS, SCHEMAS

ROOT = Path(errors.__file__).parent


@pytest.fixture(params=["strings.json", "translations/en.json", "translations/sv.json"])
def texts(request: pytest.FixtureRequest) -> dict[str, Any]:
    """Return the content of one translation file."""
    content: dict[str, Any] = json.loads((ROOT / request.param).read_text())
    return content


def test_every_error_has_a_message(texts: dict[str, Any]) -> None:
    keys = {error.key for error in errors.BridgeError.__subclasses__()}
    assert set(texts["exceptions"]) == keys
    assert all(set(item) == {"message"} for item in texts["exceptions"].values())


def test_every_action_and_field_has_texts(texts: dict[str, Any]) -> None:
    assert set(texts["services"]) == set(HANDLERS)
    for service, schema in SCHEMAS.items():
        fields = {str(key) for key in schema.schema}
        assert set(texts["services"][service]["fields"]) == fields
