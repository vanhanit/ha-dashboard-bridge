"""Persistence of the version history."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import STORAGE_KEY, STORAGE_VERSION
from .history import VersionHistory


class HistoryStore:
    """Load and save :class:`VersionHistory` in ``.storage``."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the store."""
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, STORAGE_KEY, private=True, atomic_writes=True
        )

    async def async_load(self, max_versions: int) -> VersionHistory:
        """Load the history, or start an empty one."""
        data = await self._store.async_load()
        return VersionHistory.from_dict(data, max_versions)

    async def async_save(self, history: VersionHistory) -> None:
        """Write the history to disk."""
        await self._store.async_save(history.as_dict())
