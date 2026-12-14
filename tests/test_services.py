"""Integration tests: the actions inside a running Home Assistant."""

from __future__ import annotations

from typing import Any

from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError, Unauthorized
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser

from custom_components.dashboard_bridge.const import DOMAIN

from .conftest import HEMMA_CONFIG, YAML_URL

NEW_CONFIG: dict[str, Any] = {"views": [{"title": "Energi", "cards": []}]}


async def call(
    hass: HomeAssistant, service: str, user: MockUser | None = None, **data: Any
) -> dict[str, Any]:
    from homeassistant.core import Context

    context = Context(user_id=user.id) if user else None
    result = await hass.services.async_call(
        DOMAIN, service, data, blocking=True, return_response=True, context=context
    )
    assert isinstance(result, dict)
    return result


async def stored_config(hass: HomeAssistant, url_path: str) -> dict[str, Any]:
    return await hass.data[LOVELACE_DATA].dashboards[url_path].async_load(False)


async def test_list_dashboards(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    result = await call(hass, "list_dashboards")
    by_name = {d["dashboard"]: d for d in result["dashboards"]}
    assert result["dashboards"][0]["dashboard"] == "lovelace"
    assert by_name["dashboard-hemma"] == {
        "dashboard": "dashboard-hemma",
        "title": "Hemma",
        "mode": "storage",
        "editable": True,
        "allowed": True,
    }
    assert by_name["lovelace"]["allowed"] is False
    assert by_name[YAML_URL]["editable"] is False


async def test_get_config(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    result = await call(hass, "get_config", dashboard="dashboard-hemma")
    assert result == {
        "dashboard": "dashboard-hemma",
        "title": "Hemma",
        "config": HEMMA_CONFIG,
    }


async def test_get_config_auto_generated(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    result = await call(hass, "get_config", dashboard="dashboard-garaget")
    assert result["config"] is None


async def test_not_allowed(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "get_config", dashboard="lovelace")
    assert err.value.translation_key == "dashboard_not_allowed"


async def test_allowed_but_missing(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    hass.config_entries.async_update_entry(
        config_entry, options={**config_entry.options, "allowed_dashboards": ["gone"]}
    )
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "get_config", dashboard="gone")
    assert err.value.translation_key == "dashboard_not_found"


async def test_save_backs_up_and_saves(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    result = await call(
        hass,
        "save_config",
        dashboard="dashboard-hemma",
        config=NEW_CONFIG,
        note="energy",
    )
    assert result["saved"] is True
    assert await stored_config(hass, "dashboard-hemma") == NEW_CONFIG

    versions = (await call(hass, "list_versions", dashboard="dashboard-hemma"))[
        "versions"
    ]
    assert len(versions) == 1
    assert versions[0]["version_id"] == result["backup_version_id"]
    assert versions[0]["note"] == "Before save: energy"
    assert versions[0]["views"] == 1

    version = await call(
        hass,
        "get_version",
        dashboard="dashboard-hemma",
        version_id=versions[0]["version_id"],
    )
    assert version["config"] == HEMMA_CONFIG


async def test_save_auto_generated_has_no_backup(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    result = await call(
        hass, "save_config", dashboard="dashboard-garaget", config=NEW_CONFIG
    )
    assert result["backup_version_id"] is None
    assert await stored_config(hass, "dashboard-garaget") == NEW_CONFIG


async def test_save_yaml_refused(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "save_config", dashboard=YAML_URL, config=NEW_CONFIG)
    assert err.value.translation_key == "dashboard_not_editable"


async def test_save_invalid_refused(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass, "save_config", dashboard="dashboard-hemma", config={"cards": []}
        )
    assert err.value.translation_key == "invalid_config"
    assert await stored_config(hass, "dashboard-hemma") == HEMMA_CONFIG


async def test_restore(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    saved = await call(
        hass, "save_config", dashboard="dashboard-hemma", config=NEW_CONFIG
    )
    result = await call(
        hass,
        "restore_version",
        dashboard="dashboard-hemma",
        version_id=saved["backup_version_id"],
    )
    assert await stored_config(hass, "dashboard-hemma") == HEMMA_CONFIG
    # The config that was replaced by the restore is kept as well.
    backup = await call(
        hass,
        "get_version",
        dashboard="dashboard-hemma",
        version_id=result["backup_version_id"],
    )
    assert backup["config"] == NEW_CONFIG


async def test_restore_unknown_version(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass, "restore_version", dashboard="dashboard-hemma", version_id="nope"
        )
    assert err.value.translation_key == "version_not_found"


async def test_versions_limited_and_persisted(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_storage: dict[str, Any]
) -> None:
    for index in range(5):
        await call(
            hass,
            "save_config",
            dashboard="dashboard-hemma",
            config={"views": [{"title": str(index)}]},
        )
    versions = (await call(hass, "list_versions", dashboard="dashboard-hemma"))[
        "versions"
    ]
    assert len(versions) == 3

    # Survives a reload of the entry.
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    reloaded = (await call(hass, "list_versions", dashboard="dashboard-hemma"))[
        "versions"
    ]
    assert reloaded == versions


async def test_admin_only(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_read_only_user: MockUser
) -> None:
    with pytest.raises(Unauthorized):
        await call(hass, "list_dashboards", user=hass_read_only_user)


async def test_admin_allowed(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_admin_user: MockUser
) -> None:
    result = await call(hass, "list_dashboards", user=hass_admin_user)
    assert result["dashboards"]


async def test_not_configured(hass: HomeAssistant, setup_lovelace: None) -> None:
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, DOMAIN, {})
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "list_dashboards")
    assert err.value.translation_key == "not_configured"
