# Changelog

## 0.3.0

- New actions to list, read, save, delete and restore automations made in the automation editor, with the same allow-list and backups as for dashboards.
- Two new settings: allowed automations (none by default) and whether the bridge may create new ones (off by default). New automations start switched off.
- An automation is checked like in Home Assistant's own editor before it is saved.

## 0.2.0

- New actions `get_view`, `save_view` and `delete_view`: read, add, replace or remove one view by its path, without sending the whole dashboard. The whole dashboard is backed up first, as with every change.

## 0.1.0

First release.

- Actions to list dashboards, read and save a dashboard config, and list, read and restore stored versions.
- Allow-list of dashboards, chosen in the integration's settings.
- A backup of the current config before every save and restore; the newest versions are kept (10 by default).
- Admin-only actions.
- English and Swedish translations.
