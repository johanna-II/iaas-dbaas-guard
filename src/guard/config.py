"""Runtime configuration from environment and CLI."""

from __future__ import annotations

import os
from dataclasses import dataclass

from guard.engines import FLAVORS, REGIONS, SCENARIOS, resolve_engine
from guard.exceptions import ConfigError


@dataclass(frozen=True)
class Settings:
    """Process-level settings."""

    mock_base_url: str
    ssh_user: str
    ssh_port: int

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            mock_base_url=os.environ.get("GUARD_MOCK_URL", "http://127.0.0.1:5000"),
            ssh_user=os.environ.get("GUARD_SSH_USER", "guard"),
            ssh_port=int(os.environ.get("GUARD_SSH_PORT", "2222")),
        )


def validate_request_fields(
    engine: str,
    region: str,
    flavor: str,
    scenario: str,
    network_type: str | None,
    mode: str,
    target: str | None,
) -> None:
    """Reject unknown catalog values before a cycle starts."""
    try:
        resolve_engine(engine)
    except ValueError as exc:
        raise ConfigError(str(exc)) from exc
    if region not in REGIONS:
        raise ConfigError(f"unknown region {region!r}")
    if flavor not in FLAVORS:
        raise ConfigError(f"unknown flavor {flavor!r}")
    if scenario not in SCENARIOS:
        raise ConfigError(f"unknown scenario {scenario!r}")
    if network_type not in {None, "PUBLIC", "PRIVATE"}:
        raise ConfigError(f"unknown networkType {network_type!r}")
    if mode not in {"mock", "live"}:
        raise ConfigError(f"unknown mode {mode!r}")
    if mode == "live" and target not in {"docker", "gcp", "oci"}:
        raise ConfigError("live mode requires --target docker or --target gcp (oci is deferred)")
    if target == "oci":
        raise ConfigError("OCI live is deferred; use --mode live --target docker or --target gcp")
