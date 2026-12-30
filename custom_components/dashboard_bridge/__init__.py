"""Dashboard Bridge: read and save dashboards and automations through actions."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .automation_bridge import AutomationBridge
from .automations import AutomationGateway
from .bridge import DashboardBridge
from .const import (
    AUTOMATION_STORAGE_KEY,
    CONF_ALLOWED_AUTOMATIONS,
    CONF_ALLOWED_DASHBOARDS,
    CONF_CREATE_AUTOMATIONS,
    CONF_MAX_VERSIONS,
    DEFAULT_MAX_VERSIONS,
    DOMAIN,
    STORAGE_KEY,
)
from .dashboards import DashboardGateway
from .services import async_setup_services
from .storage import HistoryStore

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


@dataclass(frozen=True, slots=True)
class BridgeData:
    """What the actions work with while the config entry is loaded."""

    dashboards: DashboardBridge
    automations: AutomationBridge


type DashboardBridgeConfigEntry = ConfigEntry[BridgeData]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions once, independent of the config entry."""
    async_setup_services(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: DashboardBridgeConfigEntry
) -> bool:
    """Set up the bridge from its config entry."""
    max_versions = int(entry.options.get(CONF_MAX_VERSIONS, DEFAULT_MAX_VERSIONS))
    store = HistoryStore(hass, STORAGE_KEY)
    automation_store = HistoryStore(hass, AUTOMATION_STORAGE_KEY)

    def allow_automation(automation_id: str) -> None:
        allowed = entry.options.get(CONF_ALLOWED_AUTOMATIONS, [])
        hass.config_entries.async_update_entry(
            entry,
            options={
                **entry.options,
                CONF_ALLOWED_AUTOMATIONS: [*allowed, automation_id],
            },
        )

    entry.runtime_data = BridgeData(
        dashboards=DashboardBridge(
            gateway=DashboardGateway(hass),
            history=await store.async_load(max_versions),
            store=store,
            allowed=entry.options.get(CONF_ALLOWED_DASHBOARDS, []),
        ),
        automations=AutomationBridge(
            gateway=AutomationGateway(hass),
            history=await automation_store.async_load(max_versions),
            store=automation_store,
            allowed=entry.options.get(CONF_ALLOWED_AUTOMATIONS, []),
            may_create=entry.options.get(CONF_CREATE_AUTOMATIONS, False),
            on_created=allow_automation,
        ),
    )
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: DashboardBridgeConfigEntry
) -> bool:
    """Unload the config entry."""
    return True
