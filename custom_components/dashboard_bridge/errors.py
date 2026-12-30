"""Errors raised by the bridge.

Each error carries a translation key from ``strings.json`` (``exceptions``),
so the message the user sees is translated.
"""

from __future__ import annotations

from homeassistant.exceptions import ServiceValidationError

from .const import DOMAIN


class BridgeError(ServiceValidationError):
    """Base class: a request the bridge refuses."""

    key: str = "unknown"

    def __init__(self, **placeholders: str) -> None:
        """Create the error with its translation placeholders."""
        super().__init__(
            translation_domain=DOMAIN,
            translation_key=self.key,
            translation_placeholders=placeholders,
        )


class NotConfiguredError(BridgeError):
    """The integration has not been set up."""

    key = "not_configured"


class DashboardNotAllowedError(BridgeError):
    """The dashboard is not on the allow-list."""

    key = "dashboard_not_allowed"


class DashboardNotFoundError(BridgeError):
    """The dashboard does not exist."""

    key = "dashboard_not_found"


class DashboardNotEditableError(BridgeError):
    """The dashboard is defined in YAML and cannot be saved."""

    key = "dashboard_not_editable"


class InvalidConfigError(BridgeError):
    """The config is not a valid dashboard config."""

    key = "invalid_config"


class VersionNotFoundError(BridgeError):
    """The version does not exist."""

    key = "version_not_found"


class AutomationNotAllowedError(BridgeError):
    """The automation is not on the allow-list."""

    key = "automation_not_allowed"


class AutomationCreateNotAllowedError(BridgeError):
    """The bridge may not create automations."""

    key = "automation_create_not_allowed"


class AutomationNotFoundError(BridgeError):
    """The automation does not exist, or wasn't made in the editor."""

    key = "automation_not_found"


class AutomationNotLoadedError(BridgeError):
    """Home Assistant did not load the new automation."""

    key = "automation_not_loaded"


class AutomationConflictError(BridgeError):
    """The automation was changed at the same time."""

    key = "automation_conflict"


class AutomationFileInvalidError(BridgeError):
    """The automations file can't be read."""

    key = "automation_file_invalid"


class AutomationVersionNotFoundError(BridgeError):
    """The version of the automation does not exist."""

    key = "automation_version_not_found"


class InvalidAutomationError(BridgeError):
    """The config is not a valid automation."""

    key = "invalid_automation"


class ViewNotFoundError(BridgeError):
    """The dashboard has no view with that path."""

    key = "view_not_found"
