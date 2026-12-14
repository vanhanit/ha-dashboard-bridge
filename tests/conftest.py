"""Shared fixtures."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dashboard_bridge.const import (
    CONF_ALLOWED_DASHBOARDS,
    CONF_MAX_VERSIONS,
    DOMAIN,
)

HEMMA_CONFIG: dict[str, Any] = {"views": [{"title": "Hem", "cards": []}]}
YAML_URL = "dashboard-yaml"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load integrations from custom_components."""


@pytest.fixture
def lovelace_storage(hass_storage: dict[str, Any]) -> dict[str, Any]:
    """Two storage dashboards: Hemma (with config) and Garaget (auto-generated)."""
    hass_storage["lovelace_dashboards"] = {
        "version": 1,
        "minor_version": 1,
        "key": "lovelace_dashboards",
        "data": {
            "items": [
                {
                    "id": "dashboard_hemma",
                    "url_path": "dashboard-hemma",
                    "title": "Hemma",
                    "icon": "mdi:home",
                    "show_in_sidebar": True,
                    "require_admin": False,
                    "mode": "storage",
                },
                {
                    "id": "dashboard_garaget",
                    "url_path": "dashboard-garaget",
                    "title": "Garaget",
                    "icon": "mdi:garage",
                    "show_in_sidebar": True,
                    "require_admin": False,
                    "mode": "storage",
                },
            ]
        },
    }
    hass_storage["lovelace.dashboard_hemma"] = {
        "version": 1,
        "minor_version": 1,
        "key": "lovelace.dashboard_hemma",
        "data": {"config": HEMMA_CONFIG},
    }
    return hass_storage


@pytest.fixture
async def setup_lovelace(hass: HomeAssistant, lovelace_storage: dict[str, Any]) -> None:
    """Set up Lovelace with the storage dashboards and one YAML dashboard."""
    assert await async_setup_component(
        hass,
        "lovelace",
        {
            "lovelace": {
                "dashboards": {
                    YAML_URL: {
                        "mode": "yaml",
                        "filename": "dashboard_yaml.yaml",
                        "title": "YAML",
                    }
                }
            }
        },
    )
    await hass.async_block_till_done()


@pytest.fixture
async def config_entry(hass: HomeAssistant, setup_lovelace: None) -> MockConfigEntry:
    """A loaded Dashboard Bridge allowing Hemma, Garaget and the YAML dashboard."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Dashboard Bridge",
        data={},
        options={
            CONF_ALLOWED_DASHBOARDS: [
                "dashboard-hemma",
                "dashboard-garaget",
                YAML_URL,
            ],
            CONF_MAX_VERSIONS: 3,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
