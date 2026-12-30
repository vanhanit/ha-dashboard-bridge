"""Config flow: choose what the bridge may change."""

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
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
import voluptuous as vol

from .automations import AutomationFileError, AutomationGateway
from .const import (
    CONF_ALLOWED_AUTOMATIONS,
    CONF_ALLOWED_DASHBOARDS,
    CONF_CREATE_AUTOMATIONS,
    CONF_MAX_VERSIONS,
    DEFAULT_MAX_VERSIONS,
    DOMAIN,
    MAX_MAX_VERSIONS,
    MIN_MAX_VERSIONS,
)
from .dashboards import DashboardGateway


async def _automation_options(
    hass: HomeAssistant, allowed: list[str]
) -> list[SelectOptionDict]:
    try:
        automations = await AutomationGateway(hass).async_all()
    except AutomationFileError:
        automations = {}
    labels = {key: str(item.get("alias", key)) for key, item in automations.items()}
    # A deleted automation stays on the list, so that it can be restored.
    labels.update({key: f"{key} (deleted)" for key in allowed if key not in labels})
    return [
        SelectOptionDict(value=key, label=label)
        for key, label in sorted(labels.items(), key=lambda item: item[1].casefold())
    ]


async def _async_schema(hass: HomeAssistant, defaults: dict[str, Any]) -> vol.Schema:
    allowed_automations = defaults.get(CONF_ALLOWED_AUTOMATIONS, [])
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
                CONF_ALLOWED_AUTOMATIONS, default=allowed_automations
            ): SelectSelector(
                SelectSelectorConfig(
                    options=await _automation_options(hass, allowed_automations),
                    multiple=True,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(
                CONF_CREATE_AUTOMATIONS,
                default=defaults.get(CONF_CREATE_AUTOMATIONS, False),
            ): BooleanSelector(),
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
        """Ask for the allowed dashboards and automations."""
        if user_input is not None:
            return self.async_create_entry(
                title="Dashboard Bridge", data={}, options=user_input
            )
        return self.async_show_form(
            step_id="user", data_schema=await _async_schema(self.hass, {})
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> DashboardBridgeOptionsFlow:
        """Return the options flow."""
        return DashboardBridgeOptionsFlow()


class DashboardBridgeOptionsFlow(OptionsFlowWithReload):
    """Change what is allowed or the number of kept versions."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options form."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=await _async_schema(self.hass, dict(self.config_entry.options)),
        )
