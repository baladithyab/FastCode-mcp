"""Configuration for the FastCode MCP server."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    """Server settings loaded from environment variables."""

    # Mode: "local" (embedded engine) or "remote" (HTTP API)
    mode: str = field(
        default_factory=lambda: os.environ.get("FASTCODE_MODE", "local")
    )

    # ── Remote mode settings ───────────────────────────────────────
    fastcode_api_url: str = field(
        default_factory=lambda: os.environ.get(
            "FASTCODE_API_URL", "http://localhost:8000"
        )
    )

    # Timeouts in seconds (remote mode only)
    timeout_load: float = field(
        default_factory=lambda: float(
            os.environ.get("FASTCODE_TIMEOUT_LOAD", "1800")
        )
    )
    timeout_query: float = field(
        default_factory=lambda: float(
            os.environ.get("FASTCODE_TIMEOUT_QUERY", "600")
        )
    )
    timeout_default: float = field(
        default_factory=lambda: float(
            os.environ.get("FASTCODE_TIMEOUT_DEFAULT", "30")
        )
    )
    timeout_session: float = field(
        default_factory=lambda: float(
            os.environ.get("FASTCODE_TIMEOUT_SESSION", "10")
        )
    )

    # ── Local mode settings ────────────────────────────────────────
    fastcode_path: str = field(
        default_factory=lambda: os.environ.get("FASTCODE_PATH", "")
    )
    fastcode_config_path: str = field(
        default_factory=lambda: os.environ.get("FASTCODE_CONFIG_PATH", "")
    )
    fastcode_repo_root: str = field(
        default_factory=lambda: os.environ.get("FASTCODE_REPO_ROOT", "./repos")
    )
    fastcode_data_dir: str = field(
        default_factory=lambda: os.environ.get("FASTCODE_DATA_DIR", "./data")
    )


def load_settings() -> Settings:
    """Load settings from environment variables."""
    return Settings()
