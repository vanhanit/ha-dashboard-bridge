"""The bridge: rules for reading, saving and restoring dashboards.

Independent of how it is called (services today), so the rules live in one
place: the allow-list, validation, and a backup before every change.
"""

from __future__ import annotations

from collections.abc import Collection
import json
from typing import Any

from . import dashboards
from .const import MAX_CONFIG_BYTES
from .errors import (
    DashboardNotAllowedError,
    DashboardNotEditableError,
    DashboardNotFoundError,
    InvalidConfigError,
    VersionNotFoundError,
    ViewNotFoundError,
)
from .history import Version, VersionHistory
from .storage import HistoryStore
from .views import ViewChange, ViewError, find_view, remove_view, upsert_view


def validate_config(config: Any) -> dict[str, Any]:
    """Check that ``config`` looks like a dashboard config and return it."""
    if not isinstance(config, dict):
        raise InvalidConfigError(reason="the config must be an object")
    views = config.get("views")
    strategy = config.get("strategy")
    if views is None and strategy is None:
        raise InvalidConfigError(reason="the config needs 'views' or 'strategy'")
    if views is not None:
        if not isinstance(views, list):
            raise InvalidConfigError(reason="'views' must be a list")
        for index, view in enumerate(views):
            if not isinstance(view, dict):
                raise InvalidConfigError(reason=f"view {index} must be an object")
    if strategy is not None and not isinstance(strategy, dict):
        raise InvalidConfigError(reason="'strategy' must be an object")
    try:
        size = len(json.dumps(config).encode())
    except (TypeError, ValueError) as err:
        raise InvalidConfigError(reason=f"not JSON serializable: {err}") from err
    if size > MAX_CONFIG_BYTES:
        raise InvalidConfigError(reason=f"too large ({size} bytes)")
    return config


class DashboardBridge:
    """Read and change the dashboards on the allow-list."""

    def __init__(
        self,
        gateway: dashboards.DashboardGateway,
        history: VersionHistory,
        store: HistoryStore,
        allowed: Collection[str],
    ) -> None:
        """Initialize the bridge."""
        self._gateway = gateway
        self._history = history
        self._store = store
        self._allowed = frozenset(allowed)

    @property
    def allowed(self) -> frozenset[str]:
        """The dashboards that may be changed."""
        return self._allowed

    def _info(self, name: str) -> dashboards.DashboardInfo:
        if name not in self._allowed:
            raise DashboardNotAllowedError(dashboard=name)
        try:
            return self._gateway.info(name)
        except dashboards.DashboardNotFoundError as err:
            raise DashboardNotFoundError(dashboard=name) from err

    def _editable(self, name: str) -> dashboards.DashboardInfo:
        info = self._info(name)
        if not info.editable:
            raise DashboardNotEditableError(dashboard=name, mode=info.mode)
        return info

    def list_dashboards(self) -> list[dict[str, Any]]:
        """Return all dashboards and whether each is on the allow-list."""
        return [
            {**info.as_dict(), "allowed": info.name in self._allowed}
            for info in self._gateway.list()
        ]

    async def async_get_config(self, name: str) -> dict[str, Any]:
        """Return the current config of an allowed dashboard."""
        info = self._info(name)
        config = await self._gateway.async_get_config(name)
        return {"dashboard": info.name, "title": info.title, "config": config}

    async def async_save_config(
        self, name: str, config: Any, note: str = ""
    ) -> dict[str, Any]:
        """Back up the current config, then save the new one."""
        self._editable(name)
        new_config = validate_config(config)
        backup = await self._async_backup(name, f"Before save: {note}".strip(": "))
        await self._gateway.async_save_config(name, new_config)
        return {
            "dashboard": name,
            "saved": True,
            "backup_version_id": backup.version_id if backup else None,
        }

    async def async_get_view(self, name: str, path: str) -> dict[str, Any]:
        """Return one view of an allowed dashboard, found by its path."""
        self._info(name)
        config = await self._async_current(name)
        index = find_view(config, path)
        if index is None:
            raise ViewNotFoundError(dashboard=name, path=path)
        return {
            "dashboard": name,
            "path": path,
            "index": index,
            "view": config["views"][index],
            "views": [_view_summary(view) for view in config["views"]],
        }

    async def async_save_view(
        self, name: str, view: Any, position: int | None = None, note: str = ""
    ) -> dict[str, Any]:
        """Add a view, or replace the one with the same path."""
        self._editable(name)
        config = await self._async_current(name)
        try:
            change = upsert_view(config, view, position)
        except ViewError as err:
            raise InvalidConfigError(reason=str(err)) from err
        path = change.config["views"][change.index]["path"]
        verb = "replace" if change.replaced else "add"
        return await self._async_apply(
            name, change, f"Before {verb} view {path}: {note}"
        )

    async def async_delete_view(
        self, name: str, path: str, note: str = ""
    ) -> dict[str, Any]:
        """Remove the view with ``path``."""
        self._editable(name)
        config = await self._async_current(name)
        if find_view(config, path) is None:
            raise ViewNotFoundError(dashboard=name, path=path)
        try:
            change = remove_view(config, path)
        except ViewError as err:
            raise InvalidConfigError(reason=str(err)) from err
        return await self._async_apply(
            name, change, f"Before delete view {path}: {note}"
        )

    async def _async_current(self, name: str) -> dict[str, Any]:
        config = await self._gateway.async_get_config(name)
        if config is None:
            raise InvalidConfigError(
                reason="the dashboard is still auto-generated; save a full config first"
            )
        return config

    async def _async_apply(
        self, name: str, change: ViewChange, note: str
    ) -> dict[str, Any]:
        new_config = validate_config(change.config)
        backup = await self._async_backup(name, note.strip().rstrip(":"))
        await self._gateway.async_save_config(name, new_config)
        return {
            "dashboard": name,
            "saved": True,
            "index": change.index,
            "replaced": change.replaced,
            "views": [_view_summary(view) for view in new_config["views"]],
            "backup_version_id": backup.version_id if backup else None,
        }

    def list_versions(self, name: str) -> list[dict[str, Any]]:
        """Return the stored versions of a dashboard, newest first."""
        self._info(name)
        return [version.summary() for version in self._history.list(name)]

    def get_version(self, name: str, version_id: str) -> dict[str, Any]:
        """Return one stored version including its config."""
        self._info(name)
        version = self._history.get(name, version_id)
        if version is None:
            raise VersionNotFoundError(dashboard=name, version_id=version_id)
        return {**version.summary(), "config": version.config}

    async def async_restore_version(self, name: str, version_id: str) -> dict[str, Any]:
        """Put a stored version back. The current config is backed up first."""
        self._editable(name)
        version = self._history.get(name, version_id)
        if version is None:
            raise VersionNotFoundError(dashboard=name, version_id=version_id)
        backup = await self._async_backup(name, f"Before restore of {version_id}")
        await self._gateway.async_save_config(name, version.config)
        return {
            "dashboard": name,
            "restored_version_id": version_id,
            "backup_version_id": backup.version_id if backup else None,
        }

    async def _async_backup(self, name: str, note: str) -> Version | None:
        current = await self._gateway.async_get_config(name)
        if current is None:
            return None
        version = self._history.add(name, current, note)
        await self._store.async_save(self._history)
        return version


def _view_summary(view: Any) -> dict[str, Any]:
    if not isinstance(view, dict):
        return {}
    return {key: view[key] for key in ("path", "title") if key in view}
