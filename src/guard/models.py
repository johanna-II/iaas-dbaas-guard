"""Typed request and result models."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Mode = Literal["mock", "live"]
Target = Literal["docker", "gcp", "oci"]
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
    expected: str = ""
    actual: str = ""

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
    goss_spec: str | None = None
    goss_mode: str | None = None
    goss_checks: list[dict[str, Any]] = field(default_factory=list)
    goss_simulated: bool = False
    goss_note: str = ""
    family: str | None = None
    engine_port: int | None = None
    match_reason: str | None = None
    tempest_failed: int | None = None
    tempest_spec: str | None = None
    tempest_conf: str | None = None
    tempest_mode: str | None = None
    tempest_checks: list[dict[str, Any]] = field(default_factory=list)
    tempest_simulated: bool = False
    tempest_note: str = ""
    lanes: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    steps: list[Step] = field(default_factory=list)
    cleaned_up: bool = False

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        return payload
