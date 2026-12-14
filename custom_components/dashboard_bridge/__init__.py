"""Dashboard Bridge: read and save chosen dashboards through actions."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .bridge import DashboardBridge
from .const import (
    CONF_ALLOWED_DASHBOARDS,
    CONF_MAX_VERSIONS,
    DEFAULT_MAX_VERSIONS,
    DOMAIN,
)
from .dashboards import DashboardGateway
from .services import async_setup_services
from .storage import HistoryStore

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type DashboardBridgeConfigEntry = ConfigEntry[DashboardBridge]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions once, independent of the config entry."""
    async_setup_services(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: DashboardBridgeConfigEntry
) -> bool:
    """Set up the bridge from its config entry."""
    max_versions = int(entry.options.get(CONF_MAX_VERSIONS, DEFAULT_MAX_VERSIONS))
    store = HistoryStore(hass)
    history = await store.async_load(max_versions)
    entry.runtime_data = DashboardBridge(
        gateway=DashboardGateway(hass),
        history=history,
        store=store,
        allowed=entry.options.get(CONF_ALLOWED_DASHBOARDS, []),
    )
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: DashboardBridgeConfigEntry
) -> bool:
    """Unload the config entry."""
    return True
