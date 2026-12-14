"""Access to Home Assistant's dashboards (Lovelace).

This is the only module that touches Lovelace internals, so a change in Home
Assistant's dashboard code only needs to be handled here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.lovelace.const import (
    LOVELACE_DATA,
    MODE_STORAGE,
    ConfigNotFound,
)
from homeassistant.core import HomeAssistant

from .const import DEFAULT_DASHBOARD

if TYPE_CHECKING:
    from homeassistant.components.lovelace.dashboard import LovelaceConfig


@dataclass(frozen=True, slots=True)
class DashboardInfo:
    """A dashboard as shown to the user."""

    name: str
    title: str
    mode: str

    @property
    def editable(self) -> bool:
        """Only dashboards stored by the UI can be saved."""
        return self.mode == MODE_STORAGE

    def as_dict(self) -> dict[str, Any]:
        """Serialize for service responses."""
        return {
            "dashboard": self.name,
            "title": self.title,
            "mode": self.mode,
            "editable": self.editable,
        }


class DashboardNotFoundError(LookupError):
    """The dashboard does not exist."""


class DashboardGateway:
    """Read and write dashboard configs."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the gateway."""
        self._hass = hass

    def _dashboards(self) -> dict[str | None, LovelaceConfig]:
        return self._hass.data[LOVELACE_DATA].dashboards

    def _resolve(self, name: str) -> LovelaceConfig:
        dashboards = self._dashboards()
        if name in dashboards:
            return dashboards[name]
        # The default dashboard is keyed by None unless it was migrated to a
        # storage dashboard called "lovelace".
        if name == DEFAULT_DASHBOARD and None in dashboards:
            return dashboards[None]
        raise DashboardNotFoundError(name)

    def list(self) -> list[DashboardInfo]:
        """Return all dashboards, the default one first."""
        result: list[DashboardInfo] = []
        for key, dashboard in self._dashboards().items():
            name = key or DEFAULT_DASHBOARD
            if any(info.name == name for info in result):
                continue
            title = (dashboard.config or {}).get("title") or (
                "Overview" if key is None else name
            )
            result.append(DashboardInfo(name=name, title=title, mode=dashboard.mode))
        result.sort(key=lambda info: (info.name != DEFAULT_DASHBOARD, info.name))
        return result

    def info(self, name: str) -> DashboardInfo:
        """Return one dashboard."""
        for info in self.list():
            if info.name == name:
                return info
        raise DashboardNotFoundError(name)

    async def async_get_config(self, name: str) -> dict[str, Any] | None:
        """Return the config, or None while the dashboard is auto-generated."""
        try:
            config = await self._resolve(name).async_load(False)
        except ConfigNotFound:
            return None
        return dict(config)

    async def async_save_config(self, name: str, config: dict[str, Any]) -> None:
        """Save the config. The dashboard must be in storage mode."""
        await self._resolve(name).async_save(config)
