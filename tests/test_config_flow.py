"""Tests for the config and options flow."""

from __future__ import annotations

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dashboard_bridge.const import (
    CONF_ALLOWED_AUTOMATIONS,
    CONF_ALLOWED_DASHBOARDS,
    CONF_CREATE_AUTOMATIONS,
    CONF_MAX_VERSIONS,
    DOMAIN,
)


async def test_user_flow(hass: HomeAssistant, setup_lovelace: None) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    options = result["data_schema"].schema[CONF_ALLOWED_DASHBOARDS].config["options"]
    assert {o["value"] for o in options} >= {
        "lovelace",
        "dashboard-hemma",
        "dashboard-garaget",
    }

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_ALLOWED_DASHBOARDS: ["dashboard-hemma"], CONF_MAX_VERSIONS: 10},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {
        CONF_ALLOWED_DASHBOARDS: ["dashboard-hemma"],
        CONF_ALLOWED_AUTOMATIONS: [],
        CONF_CREATE_AUTOMATIONS: False,
        CONF_MAX_VERSIONS: 10,
    }


async def test_single_instance(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_options_flow(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_ALLOWED_DASHBOARDS: ["dashboard-garaget"], CONF_MAX_VERSIONS: 5},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert config_entry.runtime_data.dashboards.allowed == {"dashboard-garaget"}
