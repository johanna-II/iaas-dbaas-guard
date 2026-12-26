import pytest

from guard.mock_tempest import catalog_payload, simulate_tempest
from guard.tempest_live import tempest_preflight


@pytest.mark.unit
def test_catalog_lists_bounded_checks() -> None:
    payload = catalog_payload()
    ids = [item["id"] for item in payload["checks"]]
    assert ids == [
        "identity.issue_token",
        "compute.servers_list",
        "network.api_available",
        "dbaas.engine_catalog",
        "control.health",
    ]
    assert payload["simulated"] is True
    assert "not a real Tempest cloud run" in payload["note"]


@pytest.mark.unit
def test_ok_tempest_passes_all_checks() -> None:
    payload = simulate_tempest(scenario="ok")
    assert payload["failed"] == 0
    assert payload["simulated"] is True
    assert payload["cloud"] is False
    assert payload["mode"] == "mock-simulated"
    assert all(item["status"] == "pass" for item in payload["checks"])


@pytest.mark.unit
def test_tempest_fail_names_identity() -> None:
    payload = simulate_tempest(scenario="tempest-fail")
    failed = [item["id"] for item in payload["checks"] if item["status"] == "fail"]
    assert payload["failed"] == 1
    assert failed == ["identity.issue_token"]
    assert payload["failed_check"] == "identity.issue_token"


@pytest.mark.unit
def test_preflight_does_not_create_resources() -> None:
    payload = tempest_preflight()
    assert payload["creates_resources"] is False
    assert payload["cloud"] is False
    assert payload["spec"] == "specs/tempest/catalog.yaml"
