"""File system path configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FSConfig:
    """File system paths for the ingestion pipeline.

    Attributes:
        incoming_dir: Directory where incoming ZIP files are received.
        saved_dir: Directory for successfully processed data.
        fail_dir: Directory for data that failed processing.
    """

    incoming_dir: Path
    saved_dir: Path
    fail_dir: Path

    @classmethod
    def from_env(cls) -> FSConfig:
        """Load paths from environment variables.

        Required env vars:
            INCOMING_DIR, SAVED_DIR, FAIL_DIR
        """
        return cls(
            incoming_dir=_get_required_path("INCOMING_DIR"),
            saved_dir=_get_required_path("SAVED_DIR"),
            fail_dir=_get_required_path("FAIL_DIR"),
        )

    def validate(self) -> None:
        """Validate that path values are non-empty.

        NOTE: Does NOT check existence or create directories.
              That belongs in bootstrap code (02-Config §10.2).
        """
        for field_name in ("incoming_dir", "saved_dir", "fail_dir"):
            value = getattr(self, field_name)
            if not str(value).strip():
                raise ValueError(f"FSConfig.{field_name} must not be empty.")

    def to_safe_dict(self) -> dict[str, str]:
        """Return config as a dict safe for logging."""
        return {
            "incoming_dir": str(self.incoming_dir),
            "saved_dir": str(self.saved_dir),
            "fail_dir": str(self.fail_dir),
        }


def _get_required_path(env_name: str) -> Path:
    """Read a required path from environment.

    Raises:
        EnvironmentError: If the variable is not set.
    """
    value = os.getenv(env_name)
    if not value:
        raise OSError(f"Missing required environment variable: {env_name}")
    return Path(value)
