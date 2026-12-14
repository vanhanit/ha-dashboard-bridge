"""Config flow: choose which dashboards the bridge may change."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
import voluptuous as vol

from .const import (
    CONF_ALLOWED_DASHBOARDS,
    CONF_MAX_VERSIONS,
    DEFAULT_MAX_VERSIONS,
    DOMAIN,
    MAX_MAX_VERSIONS,
    MIN_MAX_VERSIONS,
)
from .dashboards import DashboardGateway


def _schema(hass: HomeAssistant, defaults: dict[str, Any]) -> vol.Schema:
    options = [
        SelectOptionDict(
            value=info.name,
            label=f"{info.title} ({info.name})"
            + ("" if info.editable else " (YAML, read only)"),
        )
        for info in DashboardGateway(hass).list()
    ]
    return vol.Schema(
        {
            vol.Required(
                CONF_ALLOWED_DASHBOARDS,
                default=defaults.get(CONF_ALLOWED_DASHBOARDS, []),
            ): SelectSelector(
                SelectSelectorConfig(
                    options=options,
                    multiple=True,
                    mode=SelectSelectorMode.LIST,
                )
            ),
            vol.Required(
                CONF_MAX_VERSIONS,
                default=defaults.get(CONF_MAX_VERSIONS, DEFAULT_MAX_VERSIONS),
            ): vol.All(
                NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_MAX_VERSIONS,
                        max=MAX_MAX_VERSIONS,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Coerce(int),
            ),
        }
    )


class DashboardBridgeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up Dashboard Bridge."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the allowed dashboards."""
        if user_input is not None:
            return self.async_create_entry(
                title="Dashboard Bridge", data={}, options=user_input
            )
        return self.async_show_form(step_id="user", data_schema=_schema(self.hass, {}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> DashboardBridgeOptionsFlow:
        """Return the options flow."""
        return DashboardBridgeOptionsFlow()


class DashboardBridgeOptionsFlow(OptionsFlowWithReload):
    """Change the allowed dashboards or the number of kept versions."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options form."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(self.hass, dict(self.config_entry.options)),
        )
