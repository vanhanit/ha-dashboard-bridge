"""Tests for the list of automations. No Home Assistant needed."""

from __future__ import annotations

from custom_components.dashboard_bridge.automation_list import (
    find_automation,
    replace_automation,
    with_id,
)

A = {"id": "a", "alias": "A"}
B = {"id": "b", "alias": "B"}
NO_ID = {"alias": "Pasted without an id"}


def test_find() -> None:
    assert find_automation([NO_ID, A, B], "b") == 2
    assert find_automation([NO_ID, A], "b") is None


def test_with_id_orders_keys() -> None:
    config = {"mode": "single", "actions": [], "alias": "A", "id": "old"}
    assert list(with_id(config, "new").items()) == [
        ("id", "new"),
        ("alias", "A"),
        ("actions", []),
        ("mode", "single"),
    ]


def test_replace_keeps_the_others() -> None:
    before = [NO_ID, A, B]
    after = replace_automation(before, "a", {"alias": "A2"})
    assert after == [NO_ID, {"id": "a", "alias": "A2"}, B]
    assert before == [NO_ID, A, B]


def test_add_goes_last_and_none_removes() -> None:
    assert replace_automation([A], "b", {"alias": "B"}) == [A, B]
    assert replace_automation([A, B], "a", None) == [B]
    assert replace_automation([A], "b", None) == [A]
