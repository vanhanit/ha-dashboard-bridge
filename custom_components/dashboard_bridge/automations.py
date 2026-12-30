"""Access to Home Assistant's automations.

This is the only module that touches automation internals. It works like Home
Assistant's own automation editor: the same file, the same validation and a
reload of only the automation that changed.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from typing import Any

from homeassistant.components.automation.config import async_validate_config_item
from homeassistant.components.automation.const import DOMAIN as AUTOMATION_DOMAIN
from homeassistant.config import AUTOMATION_CONFIG_PATH
from homeassistant.const import CONF_ID, SERVICE_RELOAD, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er, restore_state
from homeassistant.util.file import write_utf8_file_atomic
from homeassistant.util.yaml import dump, load_yaml

from .automation_list import find_automation, replace_automation


class AutomationFileError(HomeAssistantError):
    """The automations file can't be read as a list of automations."""


class AutomationChangedError(HomeAssistantError):
    """The automation was changed by someone else at the same time."""


@dataclass(frozen=True, slots=True)
class AutomationInfo:
    """An automation as shown to the user."""

    automation_id: str
    alias: str
    entity_id: str | None
    enabled: bool | None

    def as_dict(self) -> dict[str, Any]:
        """Serialize for service responses."""
        return {
            "id": self.automation_id,
            "alias": self.alias,
            "entity_id": self.entity_id,
            "enabled": self.enabled,
        }


def _plain(config: dict[str, Any]) -> dict[str, Any]:
    """Turn YAML node classes and dates into plain JSON types."""
    result: dict[str, Any] = json.loads(json.dumps(config, default=str))
    return result


def _read(path: str) -> list[dict[str, Any]]:
    if not os.path.isfile(path):
        return []
    try:
        content = load_yaml(path)
    except HomeAssistantError as err:
        raise AutomationFileError(str(err)) from err
    if not content:
        return []
    if not isinstance(content, list) or not all(
        isinstance(item, dict) for item in content
    ):
        raise AutomationFileError("the file is not a list of automations")
    return content


def _replace(
    path: str,
    automation_id: str,
    expected: dict[str, Any] | None,
    config: dict[str, Any] | None,
) -> None:
    """Read, change and write the file in one go.

    Refuses if the automation isn't ``expected`` any more, so a change made
    in the editor after the backup is never lost.
    """
    automations = _read(path)
    index = find_automation(automations, automation_id)
    current = None if index is None else _plain(automations[index])
    if current != expected:
        raise AutomationChangedError(automation_id)
    contents = dump(replace_automation(automations, automation_id, config))
    write_utf8_file_atomic(path, contents)


class AutomationGateway:
    """Read and write the automations made in the automation editor."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the gateway."""
        self._hass = hass
        self._path = hass.config.path(AUTOMATION_CONFIG_PATH)

    def entity_id(self, automation_id: str) -> str | None:
        """Return the entity of an automation."""
        return er.async_get(self._hass).async_get_entity_id(
            AUTOMATION_DOMAIN, AUTOMATION_DOMAIN, automation_id
        )

    def automation_id(self, entity_id: str) -> str | None:
        """Return the id of the automation behind an entity."""
        entry = er.async_get(self._hass).async_get(entity_id)
        if entry is None or entry.platform != AUTOMATION_DOMAIN:
            return None
        return entry.unique_id

    def is_loaded(self, automation_id: str) -> bool:
        """Return whether Home Assistant runs the automation."""
        entity_id = self.entity_id(automation_id)
        return entity_id is not None and self._hass.states.get(entity_id) is not None

    def info(self, automation_id: str, config: dict[str, Any]) -> AutomationInfo:
        """Describe an automation."""
        entity_id = self.entity_id(automation_id)
        state = self._hass.states.get(entity_id) if entity_id else None
        return AutomationInfo(
            automation_id=automation_id,
            alias=str(config.get("alias", automation_id)),
            entity_id=entity_id,
            enabled=None if state is None else state.state == STATE_ON,
        )

    async def async_all(self) -> dict[str, dict[str, Any]]:
        """Return the config of every automation that has an id."""
        automations = await self._hass.async_add_executor_job(_read, self._path)
        return {
            str(item[CONF_ID]): _plain(item) for item in automations if CONF_ID in item
        }

    async def async_validate(self, automation_id: str, config: dict[str, Any]) -> None:
        """Validate as the editor does. Raises vol.Invalid or HomeAssistantError."""
        await async_validate_config_item(
            self._hass, automation_id, {**_plain(config), CONF_ID: automation_id}
        )

    async def async_write(
        self,
        automation_id: str,
        expected: dict[str, Any] | None,
        config: dict[str, Any] | None,
    ) -> None:
        """Change the file and load the change. ``None`` removes the automation."""
        await self._hass.async_add_executor_job(
            _replace, self._path, automation_id, expected, config
        )
        if config is None:
            if entity_id := self.entity_id(automation_id):
                er.async_get(self._hass).async_remove(entity_id)
            return
        await self._hass.services.async_call(
            AUTOMATION_DOMAIN, SERVICE_RELOAD, {CONF_ID: automation_id}, blocking=True
        )

    async def async_store_states(self) -> None:
        """Store on/off now, not in up to 15 minutes, in case of a crash."""
        await restore_state.async_get(self._hass).async_dump_states()
