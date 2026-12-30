# Dashboard Bridge

A Home Assistant integration that lets you **read, save and restore chosen dashboards and automations through actions**, with an automatic backup before every change.

It was written so that an AI assistant connected through Home Assistant's MCP server (or a script or automation) can build and update dashboards and automations. The MCP server can call actions but has no tools that change dashboards or automations. Dashboard Bridge adds those actions, with limits:

- **Allow-list.** Only the dashboards and automations you pick in the integration's settings can be read or changed. Everything else is refused. No automations are allowed until you choose them.
- **Backups.** Before every save or restore, the current config is stored as a version. The newest versions are kept per dashboard and automation (10 by default) and can be put back with one action.
- **Admin only.** The actions only work for administrator users.
- **Validation.** A dashboard must be an object with `views` (or a `strategy`). An automation goes through the same check as in Home Assistant's editor. At most 2 MB.
- **New automations start switched off**, so you can look at them first.
- **UI dashboards only.** Dashboards defined in YAML can be read but not saved.

## Installation

### HACS (recommended)
1. HACS → ⋮ → **Custom repositories** → add `https://github.com/vanhanit/ha-dashboard-bridge`, type **Integration**.
2. Install **Dashboard Bridge** and restart Home Assistant.

### Manual
Copy `custom_components/dashboard_bridge` into your `config/custom_components/` folder and restart Home Assistant.

## Setup

**Settings → Devices & services → Add integration → Dashboard Bridge.**

| Option | Meaning |
|---|---|
| Allowed dashboards | The dashboards the bridge may read and change. The default dashboard is called `lovelace`. |
| Allowed automations | The automations the bridge may read and change. Only those made in the automation editor (`automations.yaml`) can be chosen. |
| May create new automations | Off by default. An automation the bridge creates is added to the allowed ones. |
| Versions to keep per dashboard and automation | How many backups to keep for each (1–100, default 10). |

You can change them later under the integration's **Configure** button.

## Actions

All actions return data. In a script use `response_variable`; in the Developer tools → Actions page, tick **Return response**.

The `dashboard` field is the dashboard's URL path, as it appears in the browser address: `/dashboard-hemma/0` → `dashboard-hemma`.

| Action | Fields | Returns |
|---|---|---|
| `dashboard_bridge.list_dashboards` | – | All dashboards with title, mode, `editable` and `allowed` |
| `dashboard_bridge.get_config` | `dashboard` | The config (`null` while the dashboard is still auto-generated) |
| `dashboard_bridge.save_config` | `dashboard`, `config`, `note` (optional) | `backup_version_id` of the config that was replaced |
| `dashboard_bridge.list_versions` | `dashboard` | Stored versions, newest first (id, time, note, number of views) |
| `dashboard_bridge.get_version` | `dashboard`, `version_id` | One version including its config |
| `dashboard_bridge.restore_version` | `dashboard`, `version_id` | Puts the version back; the replaced config is backed up first |
| `dashboard_bridge.get_view` | `dashboard`, `path` | One view, its place, and the path and title of every view |
| `dashboard_bridge.save_view` | `dashboard`, `view`, `position` (optional), `note` (optional) | Adds the view, or replaces the view with the same `path`; the rest of the dashboard is kept |
| `dashboard_bridge.delete_view` | `dashboard`, `path`, `note` (optional) | Removes the view with that path |

Every change, including the view actions, backs up the whole dashboard first. A view needs a `path` (the part of the URL after the dashboard: `/dashboard-hemma/energi` → `energi`). `position` counts from 0; without it a new view goes last and a replaced view keeps its place.

### Examples

Read a dashboard:

```yaml
action: dashboard_bridge.get_config
data:
  dashboard: dashboard-hemma
response_variable: result
```

Save a dashboard:

```yaml
action: dashboard_bridge.save_config
data:
  dashboard: dashboard-hemma
  note: Added energy view
  config:
    views:
      - title: Energi
        path: energi
        cards: []
```

Add or update one view, without sending the rest of the dashboard:

```yaml
action: dashboard_bridge.save_view
data:
  dashboard: dashboard-hemma
  position: 1
  note: Energy view
  view:
    title: Energi
    path: energi
    type: sections
    sections: []
```

> **Templates in a config.** Home Assistant renders templates in the data of every action call, so a markdown card with `{{ states(...) }}` would be saved with the value of that moment. Wrap such strings in `{% raw %}…{% endraw %}` when you send them with an action; the card then gets the template itself.

Undo the last change:

```yaml
action: dashboard_bridge.list_versions
data:
  dashboard: dashboard-hemma
response_variable: versions
# then:
action: dashboard_bridge.restore_version
data:
  dashboard: dashboard-hemma
  version_id: "{{ versions.versions[0].version_id }}"
```

### Automations

| Action | Fields | Returns |
|---|---|---|
| `dashboard_bridge.list_automations` | – | The automations made in the editor, with id, entity, `enabled` and `allowed` |
| `dashboard_bridge.get_automation` | `automation` | The config |
| `dashboard_bridge.save_automation` | `automation` (optional), `config`, `note` (optional) | The saved config and `backup_version_id` of the one that was replaced |
| `dashboard_bridge.delete_automation` | `automation`, `note` (optional) | `backup_version_id` |
| `dashboard_bridge.list_automation_versions` | `automation` | Stored versions, newest first |
| `dashboard_bridge.get_automation_version` | `automation`, `version_id` | One version including its config |
| `dashboard_bridge.restore_automation_version` | `automation`, `version_id` | Puts the version back, also after a delete |

`automation` is the entity ID or the id. After a delete only the id works. Without `automation`, `save_automation` creates a new one.

- A new automation, or a deleted one that is restored, starts switched off. A replaced one stays on or off as it was.
- `config` can be an object or YAML text. Text is easiest with templates, as one pair of raw tags is enough:

```yaml
action: dashboard_bridge.save_automation
data:
  automation: automation.my_warning
  note: Warn earlier
  config: |-
    {% raw %}
    alias: My warning
    triggers:
      - trigger: numeric_state
        entity_id: sensor.temperature
        below: 5
    actions:
      - action: notify.notify
        data:
          message: "It is {{ states('sensor.temperature') }} °C"
    {% endraw %}
```

As with the editor, comments in `automations.yaml` are lost when it is saved, and an automation that is running is stopped when it is replaced. If someone changes the same automation while the bridge saves it, the bridge refuses instead of overwriting.

An open browser tab shows a new dashboard config after a refresh.

## Where the data is stored

Backups are kept in `config/.storage/dashboard_bridge.versions` and `dashboard_bridge.automation_versions`, which are included in Home Assistant backups. Dashboards themselves are saved through Home Assistant's own dashboard storage, exactly as when you edit them in the UI. Automations are saved in `automations.yaml`, as the editor does.

## Security notes

Anyone who can call actions as an administrator can change the allowed dashboards. Through the MCP server that includes the AI assistant you connected. Keep the allow-list to what you want it to manage. An automation can control anything in Home Assistant, so allow those with more care than dashboards.

The limits protect against mistakes, not against an administrator who wants around them: an administrator can also change the integration's settings and switch automations on. A wrong change is one `restore_version` away.

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements_test.txt
ruff format --check . && ruff check . && mypy custom_components && pytest
```

Code layout:

| File | Responsibility |
|---|---|
| `history.py` | Versions: keep, trim, find, serialize. Plain Python, no Home Assistant imports. |
| `views.py` | Find, add, replace and remove one view in a config. Plain Python. |
| `bridge.py` | The rules: allow-list, validation, backup before every change. |
| `automation_list.py` | Add, replace and remove one automation in the list. Plain Python. |
| `automation_bridge.py` | The rules for automations. |
| `automations.py` | The only module that touches Home Assistant's automation internals and file. |
| `dashboards.py` | The only module that touches Home Assistant's dashboard internals. |
| `storage.py` | Persists the history in `.storage`. |
| `services.py` | Registers the actions and maps calls to the bridge. |
| `config_flow.py` | Setup and options dialogs. |

## License

MIT
