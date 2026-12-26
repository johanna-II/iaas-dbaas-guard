"""Typed request and result models."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Mode = Literal["mock", "live"]
Target = Literal["docker", "oci"]
NetworkType = Literal["PUBLIC", "PRIVATE"]


@dataclass
class RunRequest:
    """Inputs for one harness cycle."""

    engine: str = "postgres-public"
    region: str = "kr"
    flavor: str = "db.small"
    network_type: str | None = None
    scenario: str = "ok"
    mode: Mode = "mock"
    target: Target | None = None
    timeout_s: float = 30.0
    poll_interval_s: float = 0.05

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Step:
    """One recorded lifecycle step."""

    name: str
    status: str
    detail: str = ""
    elapsed_ms: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RunResult:
    """Outcome of one harness cycle."""

    ok: bool
    mode: str
    scenario: str
    engine: str
    engine_alias: str
    region: str
    flavor: str
    network_type: str
    dbaas_id: str | None = None
    dbaas_name: str | None = None
    dbaas_status: str | None = None
    vm_id: str | None = None
    public_ip: str | None = None
    private_ip: str | None = None
    goss_failed: int | None = None
    goss_output: str = ""
    error: str | None = None
    steps: list[Step] = field(default_factory=list)
    cleaned_up: bool = False

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        return payload
