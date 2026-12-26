import pytest

from guard.exceptions import IaasMissingError, ProvisionError, TimeoutExceeded
from guard.lifecycle import find_vm, run_cycle, wait_for_stable
from guard.models import RunRequest
from mock_server.store import Store


@pytest.mark.unit
def test_ok_cycle() -> None:
    result = run_cycle(RunRequest(timeout_s=5, poll_interval_s=0), store=Store())
    assert result.ok
    assert result.goss_failed == 0
    assert result.cleaned_up
    assert result.dbaas_status == "STABLE"
    assert result.vm_id
    assert result.goss_spec == "specs/goss/postgres.yaml"
    assert [item["id"] for item in result.goss_checks] == [
        "postgres-ready",
        "postgres-select",
        "tcp:2222",
        "sshd",
    ]
    assert [step.name for step in result.steps] == [
        "tempest-api",
        "create-dbaas",
        "wait-stable",
        "find-vm",
        "goss-validate",
        "cleanup",
    ]
    assert all(step.status == "pass" for step in result.steps)
    assert result.match_reason
    assert result.tempest_failed == 0
    assert result.tempest_simulated is True
    assert result.lanes["tempest"]["status"] == "pass"
    assert result.lanes["goss"]["status"] == "pass"
    assert "not a real Tempest cloud run" in result.tempest_note


@pytest.mark.unit
@pytest.mark.parametrize(
    "engine",
    ["postgres-public", "postgres-private", "mysql-public", "mysql-private", "mysql-ha", "5633"],
)
def test_engine_ok(engine: str) -> None:
    result = run_cycle(RunRequest(engine=engine, timeout_s=5, poll_interval_s=0), store=Store())
    assert result.ok, result.error


@pytest.mark.unit
@pytest.mark.parametrize("region", ["kr", "jp", "us", "eu"])
def test_regions(region: str) -> None:
    result = run_cycle(RunRequest(region=region, timeout_s=5, poll_interval_s=0), store=Store())
    assert result.ok


@pytest.mark.unit
def test_provision_fail() -> None:
    result = run_cycle(
        RunRequest(scenario="provision-fail", timeout_s=5, poll_interval_s=0),
        store=Store(),
    )
    assert not result.ok
    assert "FAIL_TO_CREATE" in (result.error or "")
    assert result.cleaned_up


@pytest.mark.unit
def test_connect_fail() -> None:
    result = run_cycle(
        RunRequest(scenario="connect-fail", timeout_s=5, poll_interval_s=0),
        store=Store(),
    )
    assert not result.ok
    assert "FAIL_TO_CONNECT" in (result.error or "")


@pytest.mark.unit
def test_quota() -> None:
    result = run_cycle(RunRequest(scenario="quota", timeout_s=5, poll_interval_s=0), store=Store())
    assert not result.ok
    assert "quota" in (result.error or "")
    assert result.cleaned_up
    statuses = {step.name: step.status for step in result.steps}
    assert statuses["tempest-api"] == "pass"
    assert statuses["create-dbaas"] == "fail"
    assert statuses["wait-stable"] == "skip"
    assert statuses["goss-validate"] == "skip"
    assert result.lanes["goss"]["status"] == "skip"


@pytest.mark.unit
def test_iaas_missing() -> None:
    result = run_cycle(
        RunRequest(scenario="iaas-missing", timeout_s=5, poll_interval_s=0),
        store=Store(),
    )
    assert not result.ok
    assert "VM" in (result.error or "") or "vm" in (result.error or "").lower()
    assert result.cleaned_up


@pytest.mark.unit
def test_goss_fail() -> None:
    result = run_cycle(
        RunRequest(scenario="goss-fail", timeout_s=5, poll_interval_s=0),
        store=Store(),
    )
    assert not result.ok
    assert result.goss_failed == 1
    failed = [item["id"] for item in result.goss_checks if item["status"] == "fail"]
    assert failed == ["postgres-ready"]
    assert "postgres-ready" in (result.error or "")
    assert result.cleaned_up
    statuses = {step.name: step.status for step in result.steps}
    assert statuses["tempest-api"] == "pass"
    assert statuses["goss-validate"] == "fail"
    assert statuses["cleanup"] == "pass"
    assert result.lanes["tempest"]["status"] == "pass"
    assert result.lanes["goss"]["status"] == "fail"


@pytest.mark.unit
def test_tempest_fail() -> None:
    result = run_cycle(
        RunRequest(scenario="tempest-fail", timeout_s=5, poll_interval_s=0),
        store=Store(),
    )
    assert not result.ok
    assert result.tempest_failed == 1
    failed = [item["id"] for item in result.tempest_checks if item["status"] == "fail"]
    assert failed == ["identity.issue_token"]
    assert "identity.issue_token" in (result.error or "")
    assert result.cleaned_up
    statuses = {step.name: step.status for step in result.steps}
    assert statuses["tempest-api"] == "fail"
    assert statuses["create-dbaas"] == "skip"
    assert statuses["goss-validate"] == "skip"
    assert statuses["cleanup"] == "skip"
    assert result.lanes["tempest"]["status"] == "fail"
    assert result.lanes["goss"]["status"] == "skip"
    assert result.tempest_simulated is True


@pytest.mark.unit
def test_slow_eventually_ok() -> None:
    result = run_cycle(
        RunRequest(scenario="slow", timeout_s=5, poll_interval_s=0),
        store=Store(),
    )
    assert result.ok, result.error


@pytest.mark.unit
def test_wait_timeout() -> None:
    def poll() -> dict[str, str]:
        return {"instanceStatus": "PROVISIONING", "progressStatus": "CREATING"}

    with pytest.raises(TimeoutExceeded):
        wait_for_stable(poll, timeout_s=0.05, interval_s=0.01)


@pytest.mark.unit
def test_wait_provision_error() -> None:
    def poll() -> dict[str, str]:
        return {"instanceStatus": "FAIL_TO_CREATE", "progressStatus": "NONE"}

    with pytest.raises(ProvisionError):
        wait_for_stable(poll, timeout_s=1, interval_s=0)


@pytest.mark.unit
def test_find_vm_by_dbaas_id() -> None:
    servers = [{"id": "vm-1", "dbaasInstanceId": "db-1", "addresses": {"Default Network": []}}]
    assert find_vm(servers, None, "db-1")["id"] == "vm-1"


@pytest.mark.unit
def test_find_vm_missing() -> None:
    with pytest.raises(IaasMissingError):
        find_vm([], "203.0.113.10", "db-1")


@pytest.mark.unit
def test_private_network_override() -> None:
    result = run_cycle(
        RunRequest(engine="postgres-public", network_type="PRIVATE", timeout_s=5, poll_interval_s=0),
        store=Store(),
    )
    assert result.ok
    assert result.network_type == "PRIVATE"
