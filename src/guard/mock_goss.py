"""Simulated goss checks for mock mode.

Mock and the web Worker do not open SSH and do not run the goss binary.
Checks are loaded from specs/goss/*.yaml and evaluated against mock
DBaaS/VM state so the UI can show expected vs actual per named check.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC_DIR = ROOT / "specs" / "goss"

MOCK_GOSS_NOTE = (
    "This web run is mock. Mock mode does not open SSH and does not run the goss binary. "
    "Real goss over SSH is CLI Docker or CLI GCP live. Check results are evaluated from the engine spec "
    "against mock DBaaS and VM state."
)

TITLES = {
    "postgres-ready": "pg_isready",
    "postgres-select": "SELECT 1",
    "mysql-ping": "mysqladmin ping",
    "mysql-select": "SELECT 1",
    "tcp:2222": "tcp:2222",
    "sshd": "sshd",
}

KIND_BY_RESOURCE = {
    "command": "dependency",
    "port": "harness",
    "process": "harness",
}

FAIL_CHECK_BY_FAMILY = {
    "postgresql": "postgres-ready",
    "mysql": "mysql-ping",
}


@dataclass(frozen=True)
class GossCheck:
    """One simulated or parsed goss check."""

    id: str
    title: str
    spec: str
    expected: str
    actual: str
    status: str
    kind: str = "dependency"
    resource: str = "command"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def spec_filename(family: str) -> str:
    """Return the goss spec filename for an engine family."""
    return "postgres.yaml" if family == "postgresql" else "mysql.yaml"


def spec_for_family(family: str) -> str:
    """Return the repo-relative goss spec path for an engine family."""
    return f"specs/goss/{spec_filename(family)}"


def _expected_for(resource: str, body: dict[str, Any]) -> str:
    if resource == "command":
        return f"exit-status {body.get('exit-status', 0)}"
    if resource == "port":
        listening = bool(body.get("listening", True))
        return f"listening {str(listening).lower()}"
    running = bool(body.get("running", True))
    return f"running {str(running).lower()}"


def load_spec_checks(family: str) -> list[dict[str, Any]]:
    """Parse the real goss YAML into ordered check definitions."""
    path = SPEC_DIR / spec_filename(family)
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError(f"invalid goss spec {path}")
    checks: list[dict[str, Any]] = []
    spec = spec_for_family(family)
    for resource in ("command", "port", "process"):
        block = document.get(resource) or {}
        if not isinstance(block, dict):
            continue
        for check_id, raw in block.items():
            body = raw if isinstance(raw, dict) else {}
            checks.append(
                {
                    "id": str(check_id),
                    "title": TITLES.get(str(check_id), str(check_id)),
                    "spec": spec,
                    "resource": resource,
                    "kind": KIND_BY_RESOURCE[resource],
                    "exec": body.get("exec"),
                    "expected": _expected_for(resource, body),
                }
            )
    return checks


def _passing_actual(expected: str) -> str:
    return expected


def _failing_actual(resource: str) -> str:
    if resource == "command":
        return "exit-status 1"
    if resource == "port":
        return "listening false"
    return "running false"


def simulate_goss(
    *,
    family: str,
    scenario: str,
    instance_status: str,
    vm_id: str | None,
) -> dict[str, Any]:
    """Evaluate the spec checks from mock state.

    `goss-fail` fails the engine ready/ping check (pg_isready or mysqladmin ping)
    and leaves SELECT 1, tcp:2222, and sshd passing so Failed: 1 names one check.
    """
    spec = spec_for_family(family)
    fail_id = FAIL_CHECK_BY_FAMILY.get(family, "postgres-ready")
    stable = instance_status == "STABLE"
    vm_present = bool(vm_id)
    rows: list[GossCheck] = []
    for definition in load_spec_checks(family):
        resource = str(definition["resource"])
        check_id = str(definition["id"])
        expected = str(definition["expected"])
        if resource == "command":
            ok = stable and not (scenario == "goss-fail" and check_id == fail_id)
        else:
            ok = vm_present
        actual = _passing_actual(expected) if ok else _failing_actual(resource)
        rows.append(
            GossCheck(
                id=check_id,
                title=str(definition["title"]),
                spec=spec,
                expected=expected,
                actual=actual,
                status="pass" if ok else "fail",
                kind=str(definition["kind"]),
                resource=resource,
            )
        )
    failed = sum(1 for item in rows if item.status == "fail")
    output = render_goss_output(rows)
    failed_ids = [item.id for item in rows if item.status == "fail"]
    return {
        "failed": failed,
        "count": len(rows),
        "output": output,
        "vmId": vm_id,
        "spec": spec,
        "checks": [item.to_dict() for item in rows],
        "simulated": True,
        "ssh": False,
        "note": MOCK_GOSS_NOTE,
        "failed_check": failed_ids[0] if failed_ids else None,
    }


def render_goss_output(checks: list[GossCheck]) -> str:
    """Render documentation-style goss lines plus the Count/Failed summary."""
    lines: list[str] = []
    for item in checks:
        kind, attr = _goss_kind(item.id)
        if item.status == "pass":
            outcome = f"matches expectation: [{_token(item.expected)}]"
        else:
            outcome = (
                f"doesn't match, expected: [{_token(item.expected)}] "
                f"found: [{_token(item.actual)}]"
            )
        lines.append(f"{kind}: {item.id}: {attr}: {outcome}")
    failed = sum(1 for item in checks if item.status == "fail")
    lines.append(f"Count: {len(checks)}, Failed: {failed}, Skipped: 0")
    return "\n".join(lines) + "\n"


def _goss_kind(check_id: str) -> tuple[str, str]:
    if check_id.startswith("tcp:"):
        return "Port", "listening"
    if check_id == "sshd":
        return "Process", "running"
    return "Command", "exit-status"


def _token(value: str) -> str:
    if value.endswith(" 0"):
        return "0"
    if value.endswith(" 1"):
        return "1"
    if value.endswith("true"):
        return "true"
    if value.endswith("false"):
        return "false"
    return value
