"""Integration tests: the automation actions inside a running Home Assistant."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import patch

from homeassistant.config import async_hass_config_yaml
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import load_yaml
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockUser,
    async_mock_service,
)

from custom_components.dashboard_bridge.const import (
    CONF_ALLOWED_AUTOMATIONS,
    CONF_ALLOWED_DASHBOARDS,
    CONF_CREATE_AUTOMATIONS,
    CONF_MAX_VERSIONS,
    DOMAIN,
)

FILE = """\
- id: '1'
  alias: Allowed
  triggers:
  - trigger: event
    event_type: allowed
  actions:
  - action: test.run
- id: '2'
  alias: Other
  triggers:
  - trigger: event
    event_type: other
  actions:
  - action: test.run
"""

NEW_YAML = """
alias: New one
description: Tänder
triggers:
  - trigger: event
    event_type: new
    # a comment
actions:
  - action: test.run
    data:
      message: "{{ now().year }}"
"""


@pytest.fixture
def config_dir(hass: HomeAssistant, tmp_path: Path) -> Path:
    """Use a config folder with an automations file."""
    (tmp_path / "configuration.yaml").write_text(
        "automation: !include automations.yaml\n"
    )
    (tmp_path / "automations.yaml").write_text(FILE)
    hass.config.config_dir = str(tmp_path)
    return tmp_path


async def load_entry(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    """Set up automations and the bridge."""
    assert await async_setup_component(
        hass, "automation", await async_hass_config_yaml(hass)
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        options={CONF_ALLOWED_DASHBOARDS: [], CONF_MAX_VERSIONS: 3, **options},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture
async def entry(
    hass: HomeAssistant, config_dir: Path, setup_lovelace: None
) -> MockConfigEntry:
    """A bridge that may change automation 1 and create new ones."""
    return await load_entry(
        hass, **{CONF_ALLOWED_AUTOMATIONS: ["1"], CONF_CREATE_AUTOMATIONS: True}
    )


async def call(
    hass: HomeAssistant, service: str, user: MockUser | None = None, **data: Any
) -> dict[str, Any]:
    result = await hass.services.async_call(
        DOMAIN,
        service,
        data,
        blocking=True,
        return_response=True,
        context=Context(user_id=user.id) if user else None,
    )
    assert isinstance(result, dict)
    return result


def on_disk(config_dir: Path) -> list[dict[str, Any]]:
    content = load_yaml(str(config_dir / "automations.yaml"))
    assert isinstance(content, list)
    return content


async def fire(hass: HomeAssistant, event: str) -> None:
    hass.bus.async_fire(event)
    await hass.async_block_till_done()


def simple(alias: str, event: str) -> dict[str, Any]:
    return {
        "alias": alias,
        "triggers": [{"trigger": "event", "event_type": event}],
        "actions": [{"action": "test.run"}],
    }


async def test_nothing_allowed_by_default(
    hass: HomeAssistant, config_dir: Path, setup_lovelace: None
) -> None:
    await load_entry(hass)
    listed = await call(hass, "list_automations")
    assert listed["may_create"] is False
    assert [a["allowed"] for a in listed["automations"]] == [False, False]
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "get_automation", automation="1")
    assert err.value.translation_key == "automation_not_allowed"
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "save_automation", config=NEW_YAML)
    assert err.value.translation_key == "automation_create_not_allowed"
    assert (config_dir / "automations.yaml").read_text() == FILE


async def test_list(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    listed = await call(hass, "list_automations")
    assert listed["automations"][0] == {
        "id": "1",
        "alias": "Allowed",
        "entity_id": "automation.allowed",
        "enabled": True,
        "allowed": True,
    }
    assert listed["automations"][1]["allowed"] is False


@pytest.mark.parametrize("name", ["1", "automation.allowed"])
async def test_get_by_id_or_entity(
    hass: HomeAssistant, entry: MockConfigEntry, name: str
) -> None:
    result = await call(hass, "get_automation", automation=name)
    assert result["id"] == "1"
    assert result["config"]["alias"] == "Allowed"


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("automation.other", "automation_not_allowed"),
        ("2", "automation_not_allowed"),
        ("automation.missing", "automation_not_found"),
    ],
)
async def test_others_are_refused(
    hass: HomeAssistant, entry: MockConfigEntry, config_dir: Path, name: str, key: str
) -> None:
    for service, data in (
        ("get_automation", {}),
        ("save_automation", {"config": simple("X", "x")}),
        ("delete_automation", {}),
        ("list_automation_versions", {}),
        ("restore_automation_version", {"version_id": "x"}),
    ):
        with pytest.raises(ServiceValidationError) as err:
            await call(hass, service, automation=name, **data)
        assert err.value.translation_key == key
    assert (config_dir / "automations.yaml").read_text() == FILE


async def test_save_replaces_loads_and_backs_up(
    hass: HomeAssistant, entry: MockConfigEntry, config_dir: Path
) -> None:
    runs = async_mock_service(hass, "test", "run")
    result = await call(
        hass,
        "save_automation",
        automation="automation.allowed",
        config=simple("Allowed", "changed"),
        note="other event",
    )
    assert result["created"] is False
    assert result["enabled"] is True
    await fire(hass, "allowed")
    assert not runs
    await fire(hass, "changed")
    assert len(runs) == 1
    disk = on_disk(config_dir)
    assert [a["id"] for a in disk] == ["1", "2"]
    assert disk[1]["alias"] == "Other"

    versions = await call(hass, "list_automation_versions", automation="1")
    assert versions["versions"][0]["note"] == "Before save: other event"
    version_id = result["backup_version_id"]
    old = await call(
        hass, "get_automation_version", automation="1", version_id=version_id
    )
    assert old["config"]["triggers"][0]["event_type"] == "allowed"
    await call(
        hass, "restore_automation_version", automation="1", version_id=version_id
    )
    await fire(hass, "allowed")
    assert len(runs) == 2
    assert on_disk(config_dir)[0]["triggers"][0]["event_type"] == "allowed"


async def test_save_keeps_an_automation_off(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "automation.allowed"}, blocking=True
    )
    result = await call(
        hass, "save_automation", automation="1", config=simple("Allowed", "changed")
    )
    assert result["enabled"] is False


async def test_create_starts_off_and_can_be_switched_on(
    hass: HomeAssistant, entry: MockConfigEntry, config_dir: Path
) -> None:
    runs = async_mock_service(hass, "test", "run")
    states: list[str] = []
    hass.bus.async_listen(
        "state_changed",
        lambda event: (
            states.append(event.data["new_state"].state)
            if event.data["new_state"]
            and event.data["entity_id"] == "automation.new_one"
            else None
        ),
    )
    result = await call(hass, "save_automation", config=NEW_YAML)
    await hass.async_block_till_done()
    assert result["created"] is True
    assert result["entity_id"] == "automation.new_one"
    assert result["enabled"] is False
    assert "on" not in states
    assert "initial_state" not in on_disk(config_dir)[2]
    # The template reaches the file as written.
    assert on_disk(config_dir)[2]["actions"][0]["data"] == {
        "message": "{{ now().year }}"
    }
    await fire(hass, "new")
    assert not runs

    await hass.services.async_call(
        "automation", "turn_on", {"entity_id": "automation.new_one"}, blocking=True
    )
    await fire(hass, "new")
    assert len(runs) == 1
    # The bridge may change what it created, also after a restart.
    assert entry.options[CONF_ALLOWED_AUTOMATIONS] == ["1", result["id"]]
    result = await call(
        hass,
        "save_automation",
        automation="automation.new_one",
        config=simple("New one", "newer"),
    )
    assert result["enabled"] is True


async def test_raw_yaml_through_a_script_keeps_templates(
    hass: HomeAssistant, entry: MockConfigEntry, config_dir: Path
) -> None:
    """Action data is rendered as templates, so raw tags must be enough."""
    assert await async_setup_component(
        hass,
        "script",
        {
            "script": {
                "save": {
                    "sequence": [
                        {
                            "action": "dashboard_bridge.save_automation",
                            "data": {"config": "{% raw %}" + NEW_YAML + "{% endraw %}"},
                            "response_variable": "result",
                        }
                    ]
                }
            }
        },
    )
    await hass.services.async_call("script", "save", blocking=True)
    assert on_disk(config_dir)[2]["actions"][0]["data"] == {
        "message": "{{ now().year }}"
    }


async def test_delete_and_restore(
    hass: HomeAssistant, entry: MockConfigEntry, config_dir: Path
) -> None:
    result = await call(hass, "delete_automation", automation="1", note="not needed")
    await hass.async_block_till_done()
    assert hass.states.get("automation.allowed") is None
    assert [a["id"] for a in on_disk(config_dir)] == ["2"]

    restored = await call(
        hass,
        "restore_automation_version",
        automation="1",
        version_id=result["backup_version_id"],
    )
    assert restored["enabled"] is False
    assert [a["id"] for a in on_disk(config_dir)] == ["2", "1"]


@pytest.mark.parametrize(
    "config",
    [
        "alias: [",
        "just text",
        {"triggers": [], "actions": []},
        {"alias": "No actions", "triggers": []},
        {**simple("X", "x"), "triggers": [{"trigger": "no_such_trigger"}]},
        {**simple("X", "x"), "actions": [{"nonsense": 1}]},
        {**simple("X", "x"), "id": "2"},
        "alias: X\ntriggers: !include secrets.yaml\nactions: []",
    ],
)
async def test_invalid_is_refused(
    hass: HomeAssistant, entry: MockConfigEntry, config_dir: Path, config: Any
) -> None:
    for target in ({}, {"automation": "1"}):
        with pytest.raises(ServiceValidationError) as err:
            await call(hass, "save_automation", config=config, **target)
        assert err.value.translation_key == "invalid_automation"
    assert (config_dir / "automations.yaml").read_text() == FILE


async def test_new_automation_cannot_ask_to_start_on(
    hass: HomeAssistant, entry: MockConfigEntry, config_dir: Path
) -> None:
    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "save_automation",
            config={**simple("X", "x"), "initial_state": True},
        )
    assert err.value.translation_key == "invalid_automation"
    assert (config_dir / "automations.yaml").read_text() == FILE


async def test_not_included_file_is_rolled_back(
    hass: HomeAssistant, entry: MockConfigEntry, config_dir: Path
) -> None:
    (config_dir / "configuration.yaml").write_text("automation: []\n")
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "save_automation", config=NEW_YAML)
    assert err.value.translation_key == "automation_not_loaded"
    assert [a["id"] for a in on_disk(config_dir)] == ["1", "2"]


async def test_change_in_the_editor_at_the_same_time(
    hass: HomeAssistant, entry: MockConfigEntry, config_dir: Path
) -> None:
    edited = FILE.replace("event_type: allowed", "event_type: edited")

    async def edit(*args: Any) -> None:
        (config_dir / "automations.yaml").write_text(edited)

    with (
        patch(
            "custom_components.dashboard_bridge.storage.HistoryStore.async_save", edit
        ),
        pytest.raises(ServiceValidationError) as err,
    ):
        await call(hass, "save_automation", automation="1", config=simple("X", "x"))
    assert err.value.translation_key == "automation_conflict"
    assert (config_dir / "automations.yaml").read_text() == edited


async def test_unreadable_file(
    hass: HomeAssistant, entry: MockConfigEntry, config_dir: Path
) -> None:
    (config_dir / "automations.yaml").write_text("- id: [\n")
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "save_automation", automation="1", config=simple("X", "x"))
    assert err.value.translation_key == "automation_file_invalid"
    assert (config_dir / "automations.yaml").read_text() == "- id: [\n"


async def test_admin_only(
    hass: HomeAssistant, entry: MockConfigEntry, hass_read_only_user: MockUser
) -> None:
    with pytest.raises(Unauthorized):
        await call(hass, "list_automations", user=hass_read_only_user)


async def test_options_keep_a_deleted_automation(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await call(hass, "delete_automation", automation="1")
    form = await hass.config_entries.options.async_init(entry.entry_id)
    options = form["data_schema"].schema[CONF_ALLOWED_AUTOMATIONS].config["options"]
    assert {o["value"]: o["label"] for o in options} == {
        "1": "1 (deleted)",
        "2": "Other",
    }
