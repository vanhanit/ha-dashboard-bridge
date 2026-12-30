"""Actions (services) of Dashboard Bridge.

All actions are admin-only and return data (``response_variable`` in
scripts, the result in the MCP ``call_action`` tool).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from functools import partial
from typing import TYPE_CHECKING, Any, cast

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service
import voluptuous as vol

from .automation_bridge import AutomationBridge
from .bridge import DashboardBridge
from .const import (
    ATTR_AUTOMATION,
    ATTR_CONFIG,
    ATTR_DASHBOARD,
    ATTR_NOTE,
    ATTR_PATH,
    ATTR_POSITION,
    ATTR_VERSION_ID,
    ATTR_VIEW,
    DOMAIN,
    SERVICE_DELETE_AUTOMATION,
    SERVICE_DELETE_VIEW,
    SERVICE_GET_AUTOMATION,
    SERVICE_GET_AUTOMATION_VERSION,
    SERVICE_GET_CONFIG,
    SERVICE_GET_VERSION,
    SERVICE_GET_VIEW,
    SERVICE_LIST_AUTOMATION_VERSIONS,
    SERVICE_LIST_AUTOMATIONS,
    SERVICE_LIST_DASHBOARDS,
    SERVICE_LIST_VERSIONS,
    SERVICE_RESTORE_AUTOMATION_VERSION,
    SERVICE_RESTORE_VERSION,
    SERVICE_SAVE_AUTOMATION,
    SERVICE_SAVE_CONFIG,
    SERVICE_SAVE_VIEW,
)
from .errors import NotConfiguredError

if TYPE_CHECKING:
    from . import BridgeData

_DASHBOARD: dict[vol.Marker, Any] = {vol.Required(ATTR_DASHBOARD): cv.string}
_AUTOMATION: dict[vol.Marker, Any] = {vol.Required(ATTR_AUTOMATION): cv.string}
_VERSION: dict[vol.Marker, Any] = {vol.Required(ATTR_VERSION_ID): cv.string}
_NOTE: dict[vol.Marker, Any] = {vol.Optional(ATTR_NOTE, default=""): cv.string}

SCHEMAS: dict[str, vol.Schema] = {
    SERVICE_LIST_DASHBOARDS: vol.Schema({}),
    SERVICE_GET_CONFIG: vol.Schema(_DASHBOARD),
    SERVICE_SAVE_CONFIG: vol.Schema(
        {
            **_DASHBOARD,
            vol.Required(ATTR_CONFIG): dict,
            vol.Optional(ATTR_NOTE, default=""): cv.string,
        }
    ),
    SERVICE_LIST_VERSIONS: vol.Schema(_DASHBOARD),
    SERVICE_GET_VERSION: vol.Schema(
        {**_DASHBOARD, vol.Required(ATTR_VERSION_ID): cv.string}
    ),
    SERVICE_RESTORE_VERSION: vol.Schema(
        {**_DASHBOARD, vol.Required(ATTR_VERSION_ID): cv.string}
    ),
    SERVICE_GET_VIEW: vol.Schema({**_DASHBOARD, vol.Required(ATTR_PATH): cv.string}),
    SERVICE_SAVE_VIEW: vol.Schema(
        {
            **_DASHBOARD,
            vol.Required(ATTR_VIEW): dict,
            vol.Optional(ATTR_POSITION): vol.All(vol.Coerce(int), vol.Range(min=0)),
            vol.Optional(ATTR_NOTE, default=""): cv.string,
        }
    ),
    SERVICE_DELETE_VIEW: vol.Schema(
        {
            **_DASHBOARD,
            vol.Required(ATTR_PATH): cv.string,
            vol.Optional(ATTR_NOTE, default=""): cv.string,
        }
    ),
    SERVICE_LIST_AUTOMATIONS: vol.Schema({}),
    SERVICE_GET_AUTOMATION: vol.Schema(_AUTOMATION),
    SERVICE_SAVE_AUTOMATION: vol.Schema(
        {
            vol.Optional(ATTR_AUTOMATION): cv.string,
            vol.Required(ATTR_CONFIG): vol.Any(dict, str),
            **_NOTE,
        }
    ),
    SERVICE_DELETE_AUTOMATION: vol.Schema({**_AUTOMATION, **_NOTE}),
    SERVICE_LIST_AUTOMATION_VERSIONS: vol.Schema(_AUTOMATION),
    SERVICE_GET_AUTOMATION_VERSION: vol.Schema({**_AUTOMATION, **_VERSION}),
    SERVICE_RESTORE_AUTOMATION_VERSION: vol.Schema({**_AUTOMATION, **_VERSION}),
}


def _data(hass: HomeAssistant) -> BridgeData:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries or entries[0].state is not ConfigEntryState.LOADED:
        raise NotConfiguredError
    data: BridgeData = entries[0].runtime_data
    return data


def _bridge(hass: HomeAssistant) -> DashboardBridge:
    return _data(hass).dashboards


def _automations(hass: HomeAssistant) -> AutomationBridge:
    return _data(hass).automations


async def _list_dashboards(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    return {"dashboards": _bridge(hass).list_dashboards()}


async def _get_config(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    return await _bridge(hass).async_get_config(call.data[ATTR_DASHBOARD])


async def _save_config(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    return await _bridge(hass).async_save_config(
        call.data[ATTR_DASHBOARD], call.data[ATTR_CONFIG], call.data[ATTR_NOTE]
    )


async def _list_versions(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    name = call.data[ATTR_DASHBOARD]
    return {"dashboard": name, "versions": _bridge(hass).list_versions(name)}


async def _get_version(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    return _bridge(hass).get_version(
        call.data[ATTR_DASHBOARD], call.data[ATTR_VERSION_ID]
    )


async def _restore_version(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    return await _bridge(hass).async_restore_version(
        call.data[ATTR_DASHBOARD], call.data[ATTR_VERSION_ID]
    )


async def _get_view(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    return await _bridge(hass).async_get_view(
        call.data[ATTR_DASHBOARD], call.data[ATTR_PATH]
    )


async def _save_view(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    return await _bridge(hass).async_save_view(
        call.data[ATTR_DASHBOARD],
        call.data[ATTR_VIEW],
        call.data.get(ATTR_POSITION),
        call.data[ATTR_NOTE],
    )


async def _delete_view(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    return await _bridge(hass).async_delete_view(
        call.data[ATTR_DASHBOARD], call.data[ATTR_PATH], call.data[ATTR_NOTE]
    )


async def _list_automations(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    return await _automations(hass).async_list()


async def _get_automation(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    return await _automations(hass).async_get(call.data[ATTR_AUTOMATION])


async def _save_automation(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    return await _automations(hass).async_save(
        call.data.get(ATTR_AUTOMATION), call.data[ATTR_CONFIG], call.data[ATTR_NOTE]
    )


async def _delete_automation(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    return await _automations(hass).async_delete(
        call.data[ATTR_AUTOMATION], call.data[ATTR_NOTE]
    )


async def _list_automation_versions(
    hass: HomeAssistant, call: ServiceCall
) -> dict[str, Any]:
    return _automations(hass).list_versions(call.data[ATTR_AUTOMATION])


async def _get_automation_version(
    hass: HomeAssistant, call: ServiceCall
) -> dict[str, Any]:
    return _automations(hass).get_version(
        call.data[ATTR_AUTOMATION], call.data[ATTR_VERSION_ID]
    )


async def _restore_automation_version(
    hass: HomeAssistant, call: ServiceCall
) -> dict[str, Any]:
    return await _automations(hass).async_restore_version(
        call.data[ATTR_AUTOMATION], call.data[ATTR_VERSION_ID]
    )


Handler = Callable[[HomeAssistant, ServiceCall], Awaitable[dict[str, Any]]]

HANDLERS: dict[str, Handler] = {
    SERVICE_LIST_DASHBOARDS: _list_dashboards,
    SERVICE_GET_CONFIG: _get_config,
    SERVICE_SAVE_CONFIG: _save_config,
    SERVICE_LIST_VERSIONS: _list_versions,
    SERVICE_GET_VERSION: _get_version,
    SERVICE_RESTORE_VERSION: _restore_version,
    SERVICE_GET_VIEW: _get_view,
    SERVICE_SAVE_VIEW: _save_view,
    SERVICE_DELETE_VIEW: _delete_view,
    SERVICE_LIST_AUTOMATIONS: _list_automations,
    SERVICE_GET_AUTOMATION: _get_automation,
    SERVICE_SAVE_AUTOMATION: _save_automation,
    SERVICE_DELETE_AUTOMATION: _delete_automation,
    SERVICE_LIST_AUTOMATION_VERSIONS: _list_automation_versions,
    SERVICE_GET_AUTOMATION_VERSION: _get_automation_version,
    SERVICE_RESTORE_AUTOMATION_VERSION: _restore_automation_version,
}


async def _async_handle(
    hass: HomeAssistant, handler: Handler, call: ServiceCall
) -> ServiceResponse:
    return cast(ServiceResponse, await handler(hass, call))


def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions."""
    for service, handler in HANDLERS.items():
        async_register_admin_service(
            hass,
            DOMAIN,
            service,
            partial(_async_handle, hass, handler),
            schema=SCHEMAS[service],
            supports_response=SupportsResponse.ONLY,
        )
