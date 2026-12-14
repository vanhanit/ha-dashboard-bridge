"""Unit tests for the version history (no Home Assistant needed)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import count

import pytest

from custom_components.dashboard_bridge.history import Version, VersionHistory


def make_history(max_versions: int = 3) -> VersionHistory:
    ids = count(1)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    ticks = count()
    return VersionHistory(
        max_versions=max_versions,
        _id_factory=lambda: f"v{next(ids)}",
        _clock=lambda: start + timedelta(minutes=next(ticks)),
    )


def test_add_keeps_newest_first() -> None:
    history = make_history()
    history.add("hemma", {"views": [1]}, "first")
    history.add("hemma", {"views": [1, 2]}, "second")
    assert [v.version_id for v in history.list("hemma")] == ["v2", "v1"]


def test_add_trims_to_limit() -> None:
    history = make_history(max_versions=2)
    for _ in range(4):
        history.add("hemma", {"views": []})
    assert [v.version_id for v in history.list("hemma")] == ["v4", "v3"]


def test_dashboards_are_independent() -> None:
    history = make_history(max_versions=1)
    history.add("hemma", {"views": []})
    history.add("garaget", {"views": []})
    assert len(history.list("hemma")) == 1
    assert len(history.list("garaget")) == 1


def test_add_stores_a_copy() -> None:
    history = make_history()
    config = {"views": [{"title": "A"}]}
    history.add("hemma", config)
    config["views"][0]["title"] = "changed"
    assert history.list("hemma")[0].config["views"][0]["title"] == "A"


def test_get() -> None:
    history = make_history()
    history.add("hemma", {"views": []})
    assert history.get("hemma", "v1") is not None
    assert history.get("hemma", "missing") is None
    assert history.get("other", "v1") is None


def test_set_max_versions_trims() -> None:
    history = make_history(max_versions=5)
    for _ in range(5):
        history.add("hemma", {"views": []})
    history.set_max_versions(2)
    assert len(history.list("hemma")) == 2


@pytest.mark.parametrize("value", [0, -1])
def test_invalid_limit(value: int) -> None:
    with pytest.raises(ValueError, match="at least 1"):
        VersionHistory(max_versions=value)
    history = make_history()
    with pytest.raises(ValueError, match="at least 1"):
        history.set_max_versions(value)


def test_round_trip() -> None:
    history = make_history()
    history.add("hemma", {"views": [{"title": "A"}]}, "note")
    restored = VersionHistory.from_dict(history.as_dict(), max_versions=3)
    assert restored.list("hemma") == history.list("hemma")


def test_from_dict_applies_limit_and_handles_none() -> None:
    history = make_history(max_versions=5)
    for _ in range(5):
        history.add("hemma", {"views": []})
    assert len(VersionHistory.from_dict(history.as_dict(), 2).list("hemma")) == 2
    assert VersionHistory.from_dict(None, 2).list("hemma") == []


def test_summary_counts_views() -> None:
    version = Version("x", datetime(2026, 1, 1, tzinfo=UTC), "n", {"views": [{}, {}]})
    assert version.summary()["views"] == 2
    no_views = Version("y", datetime(2026, 1, 1, tzinfo=UTC), "", {"strategy": {}})
    assert no_views.summary()["views"] == 0
