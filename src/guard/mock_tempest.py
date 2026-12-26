"""Simulated Tempest-style API checks for mock mode.

Mock and the web Worker do not run the Tempest suite and do not talk to
an OpenStack cloud. Checks are loaded from specs/tempest/catalog.yaml.
Pass or fail is keyed off the scenario so the UI can show which catalog
row failed. The simulator does not call the HTTP paths listed on those
rows.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
CATALOG_PATH = ROOT / "specs" / "tempest" / "catalog.yaml"
CONF_PATH = ROOT / "specs" / "tempest" / "tempest.conf"
SPEC_REL = "specs/tempest/catalog.yaml"
CONF_REL = "specs/tempest/tempest.conf"

MOCK_TEMPEST_NOTE = (
    "This run is mock. Mock mode does not execute the Tempest suite and does "
    "not talk to an OpenStack cloud. Mock Tempest loads the bounded catalog "
    "and keys pass or fail off the scenario. tempest-fail fails "
    "identity.issue_token. The simulator does not call POST "
    "/api/identity/tokens. A mock run is not a real Tempest cloud run."
)

FAIL_CHECK = "identity.issue_token"


@dataclass(frozen=True)
class TempestCheck:
    """One simulated Tempest API check."""

    id: str
    title: str
    spec: str
    expected: str
    actual: str
    status: str
    service: str
    method: str
    path: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_catalog() -> dict[str, Any]:
    """Load the bounded Tempest scenario catalog."""
    document = yaml.safe_load(CATALOG_PATH.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError(f"invalid Tempest catalog {CATALOG_PATH}")
    return document


def load_catalog_checks() -> list[dict[str, Any]]:
    """Return ordered Tempest check definitions."""
    checks = load_catalog().get("checks") or []
    if not isinstance(checks, list):
        raise ValueError("Tempest catalog checks must be a list")
    rows: list[dict[str, Any]] = []
    for item in checks:
        if isinstance(item, dict) and item.get("id"):
            rows.append(item)
    return rows


def catalog_payload() -> dict[str, Any]:
    """Public catalog document for the mock API."""
    document = load_catalog()
    return {
        "suite": document.get("suite"),
        "description": document.get("description"),
        "spec": SPEC_REL,
        "conf": CONF_REL,
        "checks": load_catalog_checks(),
        "simulated": True,
        "note": MOCK_TEMPEST_NOTE,
    }


def simulate_tempest(*, scenario: str) -> dict[str, Any]:
    """Load the bounded catalog and key pass or fail off the scenario.

    `tempest-fail` fails identity.issue_token and leaves the other catalog
    rows passing so the failed check is named. This function does not
    call POST /api/identity/tokens or the other listed paths.
    """
    rows: list[TempestCheck] = []
    for definition in load_catalog_checks():
        check_id = str(definition["id"])
        expected = str(definition.get("expected") or "ok")
        failed = scenario == "tempest-fail" and check_id == FAIL_CHECK
        rows.append(
            TempestCheck(
                id=check_id,
                title=str(definition.get("title") or check_id),
                spec=SPEC_REL,
                expected=expected,
                actual="token rejected" if failed else expected,
                status="fail" if failed else "pass",
                service=str(definition.get("service") or ""),
                method=str(definition.get("method") or "GET"),
                path=str(definition.get("path") or ""),
            )
        )
    failed_ids = [item.id for item in rows if item.status == "fail"]
    return {
        "failed": len(failed_ids),
        "count": len(rows),
        "spec": SPEC_REL,
        "conf": CONF_REL,
        "checks": [item.to_dict() for item in rows],
        "simulated": True,
        "cloud": False,
        "mode": "mock-simulated",
        "note": MOCK_TEMPEST_NOTE,
        "failed_check": failed_ids[0] if failed_ids else None,
    }
