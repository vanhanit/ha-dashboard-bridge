"""Constants for Dashboard Bridge."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "dashboard_bridge"

CONF_ALLOWED_DASHBOARDS: Final = "allowed_dashboards"
CONF_ALLOWED_AUTOMATIONS: Final = "allowed_automations"
CONF_CREATE_AUTOMATIONS: Final = "create_automations"
CONF_MAX_VERSIONS: Final = "max_versions"

DEFAULT_MAX_VERSIONS: Final = 10
MIN_MAX_VERSIONS: Final = 1
MAX_MAX_VERSIONS: Final = 100

# The default dashboard ("Overview") has no url_path in Home Assistant.
# We expose it under this name so it can be selected and addressed.
DEFAULT_DASHBOARD: Final = "lovelace"

# Upper bound for a single config, to protect the storage files.
MAX_CONFIG_BYTES: Final = 2 * 1024 * 1024

STORAGE_KEY: Final = f"{DOMAIN}.versions"
AUTOMATION_STORAGE_KEY: Final = f"{DOMAIN}.automation_versions"
STORAGE_VERSION: Final = 1

ATTR_DASHBOARD: Final = "dashboard"
ATTR_AUTOMATION: Final = "automation"
ATTR_CONFIG: Final = "config"
ATTR_NOTE: Final = "note"
ATTR_VERSION_ID: Final = "version_id"
ATTR_VIEW: Final = "view"
ATTR_PATH: Final = "path"
ATTR_POSITION: Final = "position"

SERVICE_LIST_DASHBOARDS: Final = "list_dashboards"
SERVICE_GET_CONFIG: Final = "get_config"
SERVICE_SAVE_CONFIG: Final = "save_config"
SERVICE_LIST_VERSIONS: Final = "list_versions"
SERVICE_GET_VERSION: Final = "get_version"
SERVICE_RESTORE_VERSION: Final = "restore_version"
SERVICE_GET_VIEW: Final = "get_view"
SERVICE_SAVE_VIEW: Final = "save_view"
SERVICE_DELETE_VIEW: Final = "delete_view"
SERVICE_LIST_AUTOMATIONS: Final = "list_automations"
SERVICE_GET_AUTOMATION: Final = "get_automation"
SERVICE_SAVE_AUTOMATION: Final = "save_automation"
SERVICE_DELETE_AUTOMATION: Final = "delete_automation"
SERVICE_LIST_AUTOMATION_VERSIONS: Final = "list_automation_versions"
SERVICE_GET_AUTOMATION_VERSION: Final = "get_automation_version"
SERVICE_RESTORE_AUTOMATION_VERSION: Final = "restore_automation_version"
