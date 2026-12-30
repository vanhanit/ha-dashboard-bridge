"""Find, add, replace and remove one automation in the list of automations.

Pure Python on purpose, like :mod:`.views`. The list is the content of
``automations.yaml``. Automations that aren't touched are kept as they are.
"""

from __future__ import annotations

from typing import Any

CONF_ID = "id"

# The order in which Home Assistant's own editor writes the keys.
_KEY_ORDER = (
    "alias",
    "description",
    "triggers",
    "trigger",
    "conditions",
    "condition",
    "actions",
    "action",
)


def find_automation(
    automations: list[dict[str, Any]], automation_id: str
) -> int | None:
    """Return the place of the automation with ``automation_id``, or None."""
    return next(
        (
            index
            for index, item in enumerate(automations)
            if item.get(CONF_ID) == automation_id
        ),
        None,
    )


def with_id(config: dict[str, Any], automation_id: str) -> dict[str, Any]:
    """Return a copy with the id first and the keys in the editor's order."""
    ordered: dict[str, Any] = {CONF_ID: automation_id}
    ordered.update({key: config[key] for key in _KEY_ORDER if key in config})
    ordered.update({key: value for key, value in config.items() if key != CONF_ID})
    return ordered


def replace_automation(
    automations: list[dict[str, Any]],
    automation_id: str,
    config: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Return a new list with the automation set to ``config``.

    A new automation goes last. ``None`` removes it.
    """
    result = list(automations)
    index = find_automation(result, automation_id)
    if config is None:
        if index is not None:
            del result[index]
    elif index is None:
        result.append(with_id(config, automation_id))
    else:
        result[index] = with_id(config, automation_id)
    return result
