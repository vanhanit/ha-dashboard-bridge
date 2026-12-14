# Changelog

## 0.2.0

- New actions `get_view`, `save_view` and `delete_view`: read, add, replace or remove one view by its path, without sending the whole dashboard. The whole dashboard is backed up first, as with every change.

## 0.1.0

First release.

- Actions to list dashboards, read and save a dashboard config, and list, read and restore stored versions.
- Allow-list of dashboards, chosen in the integration's settings.
- A backup of the current config before every save and restore; the newest versions are kept (10 by default).
- Admin-only actions.
- English and Swedish translations.
