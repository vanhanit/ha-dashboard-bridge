"""Find, add, replace and remove one view in a dashboard config.

Plain Python, no Home Assistant imports. Views are matched by their ``path``
(the part of the URL after the dashboard, e.g. ``energi``). The functions
never change the config they are given; they return a new one.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class ViewError(ValueError):
    """The request does not fit the config."""


@dataclass(frozen=True, slots=True)
class ViewChange:
    """The result of a change: the new config and what happened."""

    config: dict[str, Any]
    index: int
    replaced: bool


def view_path(view: Any) -> str:
    """Return the path of a view, or raise if it has none."""
    if not isinstance(view, dict):
        raise ViewError("the view must be an object")
    path = view.get("path")
    if not isinstance(path, str) or not path.strip():
        raise ViewError("the view needs a 'path'")
    return path


def _views(config: dict[str, Any]) -> list[Any]:
    views = config.get("views")
    if not isinstance(views, list):
        raise ViewError("the dashboard has no list of views")
    return views


def find_view(config: dict[str, Any], path: str) -> int | None:
    """Return the index of the view with ``path``, or None."""
    for index, view in enumerate(_views(config)):
        if isinstance(view, dict) and view.get("path") == path:
            return index
    return None


def upsert_view(
    config: dict[str, Any], view: dict[str, Any], position: int | None = None
) -> ViewChange:
    """Replace the view with the same path, or add it.

    A replaced view keeps its place unless ``position`` is given. A new view
    goes to ``position`` (0 = first), or last when it is None. Positions past
    the end mean last.
    """
    path = view_path(view)
    views = list(_views(config))
    index = find_view(config, path)
    replaced = index is not None
    if index is not None:
        if position is None:
            views[index] = view
        else:
            del views[index]
            index = None
    if index is None:
        index = len(views) if position is None else max(0, min(position, len(views)))
        views.insert(index, view)
    return ViewChange({**config, "views": views}, index, replaced)


def remove_view(config: dict[str, Any], path: str) -> ViewChange:
    """Remove the view with ``path``."""
    index = find_view(config, path)
    if index is None:
        raise ViewError(f"no view with path '{path}'")
    views = list(_views(config))
    del views[index]
    if not views:
        raise ViewError("a dashboard needs at least one view")
    return ViewChange({**config, "views": views}, index, True)
