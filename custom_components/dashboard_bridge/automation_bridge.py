"""The rules for reading, saving and restoring automations.

The same rules as for dashboards: an allow-list, validation, and a backup
before every change. A new automation starts switched off.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Collection
import json
import time
from typing import Any

from homeassistant.exceptions import HomeAssistantError
import voluptuous as vol
import yaml

from .automation_list import CONF_ID, with_id
from .automations import (
    AutomationChangedError,
    AutomationFileError,
    AutomationGateway,
)
from .const import MAX_CONFIG_BYTES
from .errors import (
    AutomationConflictError,
    AutomationCreateNotAllowedError,
    AutomationFileInvalidError,
    AutomationNotAllowedError,
    AutomationNotFoundError,
    AutomationNotLoadedError,
    AutomationVersionNotFoundError,
    InvalidAutomationError,
)
from .history import Version, VersionHistory
from .storage import HistoryStore

CONF_INITIAL_STATE = "initial_state"
_ENTITY_PREFIX = "automation."


def parse_config(config: Any) -> dict[str, Any]:
    """Return the config as an object. Text is read as YAML."""
    if isinstance(config, str):
        try:
            # Not Home Assistant's loader: that one can include other files.
            config = yaml.safe_load(config)
        except yaml.YAMLError as err:
            raise InvalidAutomationError(reason=f"not valid YAML: {err}") from err
    if not isinstance(config, dict):
        raise InvalidAutomationError(reason="the config must be an object")
    if not config.get("alias"):
        raise InvalidAutomationError(reason="the config needs an 'alias'")
    try:
        text = json.dumps(config)
    except (TypeError, ValueError) as err:
        raise InvalidAutomationError(reason=f"not JSON serializable: {err}") from err
    if (size := len(text.encode())) > MAX_CONFIG_BYTES:
        raise InvalidAutomationError(reason=f"too large ({size} bytes)")
    result: dict[str, Any] = json.loads(text)  # only plain JSON types
    return result


class AutomationBridge:
    """Read and change the automations on the allow-list."""

    def __init__(
        self,
        *,
        gateway: AutomationGateway,
        history: VersionHistory,
        store: HistoryStore,
        allowed: Collection[str],
        may_create: bool,
        on_created: Callable[[str], None],
    ) -> None:
        """Initialize the bridge. ``on_created`` adds an id to the allow-list."""
        self._gateway = gateway
        self._history = history
        self._store = store
        self._allowed = set(allowed)
        self._may_create = may_create
        self._on_created = on_created
        self._lock = asyncio.Lock()

    @property
    def allowed(self) -> frozenset[str]:
        """The ids of the automations that may be changed."""
        return frozenset(self._allowed)

    def _resolve(self, automation: str) -> str:
        """Return the id for an id or entity_id, if it is on the allow-list."""
        automation_id: str | None = automation
        if automation.startswith(_ENTITY_PREFIX):
            automation_id = self._gateway.automation_id(automation)
            if automation_id is None:
                raise AutomationNotFoundError(automation=automation)
        if automation_id is None or automation_id not in self._allowed:
            raise AutomationNotAllowedError(automation=automation)
        return automation_id

    async def _async_all(self) -> dict[str, dict[str, Any]]:
        try:
            return await self._gateway.async_all()
        except AutomationFileError as err:
            raise AutomationFileInvalidError(reason=str(err)) from err

    async def _async_current(self, automation: str) -> tuple[str, dict[str, Any]]:
        automation_id = self._resolve(automation)
        config = (await self._async_all()).get(automation_id)
        if config is None:
            raise AutomationNotFoundError(automation=automation)
        return automation_id, config

    async def async_list(self) -> dict[str, Any]:
        """Return all automations and whether each is on the allow-list."""
        automations = await self._async_all()
        return {
            "may_create": self._may_create,
            "automations": [
                {
                    **self._gateway.info(automation_id, config).as_dict(),
                    "allowed": automation_id in self._allowed,
                }
                for automation_id, config in automations.items()
            ],
        }

    async def async_get(self, automation: str) -> dict[str, Any]:
        """Return the config of an allowed automation."""
        automation_id, config = await self._async_current(automation)
        return self._result(automation_id, config)

    async def async_save(
        self, automation: str | None, config: Any, note: str = ""
    ) -> dict[str, Any]:
        """Replace an automation, or create one when ``automation`` is None."""
        new_config = parse_config(config)
        async with self._lock:
            if automation is None:
                return await self._async_create(new_config)
            automation_id, current = await self._async_current(automation)
            new_config = await self._async_validated(automation_id, new_config)
            backup = await self._async_backup(
                automation_id, current, f"Before save: {note}".strip(": ")
            )
            await self._async_write(automation_id, current, new_config)
            return {
                **self._result(automation_id, new_config),
                "created": False,
                "backup_version_id": backup.version_id,
            }

    async def async_delete(self, automation: str, note: str = "") -> dict[str, Any]:
        """Back up an automation, then remove it."""
        async with self._lock:
            automation_id, current = await self._async_current(automation)
            backup = await self._async_backup(
                automation_id, current, f"Before delete: {note}".strip(": ")
            )
            await self._async_write(automation_id, current, None)
            return {
                "id": automation_id,
                "deleted": True,
                "backup_version_id": backup.version_id,
            }

    def list_versions(self, automation: str) -> dict[str, Any]:
        """Return the stored versions of an automation, newest first."""
        automation_id = self._resolve(automation)
        return {
            "id": automation_id,
            "versions": [
                _version_summary(version)
                for version in self._history.list(automation_id)
            ],
        }

    def get_version(self, automation: str, version_id: str) -> dict[str, Any]:
        """Return one stored version including its config."""
        version = self._version(self._resolve(automation), version_id)
        return {**_version_summary(version), "config": version.config}

    async def async_restore_version(
        self, automation: str, version_id: str
    ) -> dict[str, Any]:
        """Put a stored version back, also when the automation was deleted."""
        async with self._lock:
            automation_id = self._resolve(automation)
            version = self._version(automation_id, version_id)
            config = await self._async_validated(automation_id, version.config)
            current = (await self._async_all()).get(automation_id)
            backup: Version | None = None
            if current is None:
                await self._async_add_switched_off(automation_id, config)
            else:
                backup = await self._async_backup(
                    automation_id, current, f"Before restore of {version_id}"
                )
                await self._async_write(automation_id, current, config)
            return {
                **self._result(automation_id, config),
                "restored_version_id": version_id,
                "backup_version_id": backup.version_id if backup else None,
            }

    async def _async_create(self, config: dict[str, Any]) -> dict[str, Any]:
        if not self._may_create:
            raise AutomationCreateNotAllowedError
        if CONF_ID in config:
            raise InvalidAutomationError(
                reason="a new automation can't have an 'id'; "
                "use the 'automation' field to replace one"
            )
        existing = await self._async_all()
        number = time.time_ns() // 1_000_000  # the editor makes ids the same way
        while str(number) in existing:
            number += 1
        automation_id = str(number)
        new_config = await self._async_validated(automation_id, config)
        await self._async_add_switched_off(automation_id, new_config)
        self._allowed.add(automation_id)
        self._on_created(automation_id)
        return {
            **self._result(automation_id, new_config),
            "created": True,
            "backup_version_id": None,
        }

    async def _async_add_switched_off(
        self, automation_id: str, config: dict[str, Any]
    ) -> None:
        """Add an automation without it ever being on.

        It is first loaded with ``initial_state: false``. Without that setting
        it then keeps its last state, off, and can be switched on for good.
        """
        if config.get(CONF_INITIAL_STATE):
            raise InvalidAutomationError(
                reason="'initial_state' can't be on for an automation that is added"
            )
        off = {**config, CONF_INITIAL_STATE: False}
        await self._async_write(automation_id, None, off)
        if not self._gateway.is_loaded(automation_id):
            await self._async_write(automation_id, off, None)
            raise AutomationNotLoadedError
        if CONF_INITIAL_STATE not in config:
            await self._async_write(automation_id, off, config)
        await self._gateway.async_store_states()

    async def _async_validated(
        self, automation_id: str, config: dict[str, Any]
    ) -> dict[str, Any]:
        """Return the config with its id, if Home Assistant accepts it."""
        if config.get(CONF_ID, automation_id) != automation_id:
            raise InvalidAutomationError(
                reason="the 'id' in the config belongs to another automation"
            )
        result = with_id(config, automation_id)
        try:
            await self._gateway.async_validate(automation_id, result)
        except (vol.Invalid, HomeAssistantError) as err:
            raise InvalidAutomationError(reason=str(err)) from err
        return result

    async def _async_write(
        self,
        automation_id: str,
        expected: dict[str, Any] | None,
        config: dict[str, Any] | None,
    ) -> None:
        try:
            await self._gateway.async_write(automation_id, expected, config)
        except AutomationChangedError as err:
            raise AutomationConflictError(automation=automation_id) from err
        except AutomationFileError as err:
            raise AutomationFileInvalidError(reason=str(err)) from err

    async def _async_backup(
        self, automation_id: str, config: dict[str, Any], note: str
    ) -> Version:
        version = self._history.add(automation_id, config, note)
        await self._store.async_save(self._history)
        return version

    def _version(self, automation_id: str, version_id: str) -> Version:
        version = self._history.get(automation_id, version_id)
        if version is None:
            raise AutomationVersionNotFoundError(
                automation=automation_id, version_id=version_id
            )
        return version

    def _result(self, automation_id: str, config: dict[str, Any]) -> dict[str, Any]:
        info = self._gateway.info(automation_id, config)
        return {**info.as_dict(), "config": config}


def _version_summary(version: Version) -> dict[str, Any]:
    return {
        "version_id": version.version_id,
        "created": version.created.isoformat(),
        "note": version.note,
        "alias": version.config.get("alias"),
    }
