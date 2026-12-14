"""Version history of dashboard configs.

Pure Python on purpose: no Home Assistant imports, so the rules for keeping,
trimming and finding versions can be unit tested on their own. Persistence is
handled by :mod:`.storage`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
import copy
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
import uuid


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


def _utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class Version:
    """A saved copy of a dashboard config, as it was before a change."""

    version_id: str
    created: datetime
    note: str
    config: dict[str, Any]

    def summary(self) -> dict[str, Any]:
        """Describe the version without its (large) config."""
        views = self.config.get("views")
        return {
            "version_id": self.version_id,
            "created": self.created.isoformat(),
            "note": self.note,
            "views": len(views) if isinstance(views, list) else 0,
        }

    def as_dict(self) -> dict[str, Any]:
        """Serialize for storage."""
        return {
            "version_id": self.version_id,
            "created": self.created.isoformat(),
            "note": self.note,
            "config": self.config,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Version:
        """Deserialize from storage."""
        return cls(
            version_id=str(data["version_id"]),
            created=datetime.fromisoformat(str(data["created"])),
            note=str(data.get("note", "")),
            config=dict(data["config"]),
        )


@dataclass(slots=True)
class VersionHistory:
    """Keeps the newest ``max_versions`` versions per dashboard, newest first."""

    max_versions: int
    _versions: dict[str, list[Version]] = field(default_factory=dict)
    _id_factory: Callable[[], str] = _new_id
    _clock: Callable[[], datetime] = _utcnow

    def __post_init__(self) -> None:
        """Validate the limit."""
        if self.max_versions < 1:
            raise ValueError("max_versions must be at least 1")

    def add(self, dashboard: str, config: Mapping[str, Any], note: str = "") -> Version:
        """Store a copy of ``config`` as the newest version of ``dashboard``."""
        version = Version(
            version_id=self._id_factory(),
            created=self._clock(),
            note=note,
            config=copy.deepcopy(dict(config)),
        )
        versions = self._versions.setdefault(dashboard, [])
        versions.insert(0, version)
        del versions[self.max_versions :]
        return version

    def list(self, dashboard: str) -> list[Version]:
        """Return the versions of ``dashboard``, newest first."""
        return list(self._versions.get(dashboard, []))

    def get(self, dashboard: str, version_id: str) -> Version | None:
        """Return one version, or None if it does not exist."""
        return next(
            (
                v
                for v in self._versions.get(dashboard, [])
                if v.version_id == version_id
            ),
            None,
        )

    def set_max_versions(self, max_versions: int) -> None:
        """Change the limit and drop versions above it."""
        if max_versions < 1:
            raise ValueError("max_versions must be at least 1")
        self.max_versions = max_versions
        for versions in self._versions.values():
            del versions[max_versions:]

    def as_dict(self) -> dict[str, Any]:
        """Serialize for storage."""
        return {
            dashboard: [v.as_dict() for v in versions]
            for dashboard, versions in self._versions.items()
        }

    @classmethod
    def from_dict(
        cls, data: Mapping[str, Any] | None, max_versions: int
    ) -> VersionHistory:
        """Deserialize from storage, applying the current limit."""
        history = cls(max_versions=max_versions)
        for dashboard, versions in (data or {}).items():
            history._versions[dashboard] = [
                Version.from_dict(item) for item in versions
            ][:max_versions]
        return history
