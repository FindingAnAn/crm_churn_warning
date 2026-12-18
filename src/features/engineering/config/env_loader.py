"""Shared environment loading helpers for the engineering feature package."""

from __future__ import annotations

import os


def require_env(name: str) -> str:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value.strip()


def parse_bool(name: str) -> bool:
    value = require_env(name).lower()
    if value in {"1", "true", "yes", "y", "on"}:
        return True
    if value in {"0", "false", "no", "n", "off"}:
        return False
    raise ValueError(f"Invalid boolean value for {name}: {value}")


def parse_int(name: str) -> int:
    return int(require_env(name))


def parse_optional_int(name: str) -> int | None:
    value = os.getenv(name)
    if value is None:
        return None

    normalized = value.strip().lower()
    if not normalized or normalized in {"none", "null"}:
        return None

    return int(normalized)
