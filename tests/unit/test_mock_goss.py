import pytest

from guard.goss_result import parse_goss_output
from guard.mock_goss import simulate_goss, spec_for_family


@pytest.mark.unit
def test_postgres_spec_name() -> None:
    assert spec_for_family("postgresql") == "specs/goss/postgres.yaml"
    assert spec_for_family("mysql") == "specs/goss/mysql.yaml"


@pytest.mark.unit
def test_ok_simulates_four_passing_checks() -> None:
    payload = simulate_goss(
        family="postgresql",
        scenario="ok",
        instance_status="STABLE",
        vm_id="vm-1",
    )
    assert payload["failed"] == 0
    assert payload["spec"] == "specs/goss/postgres.yaml"
    assert payload["ssh"] is False
    ids = [item["id"] for item in payload["checks"]]
    assert ids == ["postgres-ready", "postgres-select", "tcp:2222", "sshd"]
    assert [item["title"] for item in payload["checks"]] == ["pg_isready", "SELECT 1", "tcp:2222", "sshd"]
    assert [item["kind"] for item in payload["checks"]] == ["dependency", "dependency", "harness", "harness"]
    summary = parse_goss_output(payload["output"])
    assert summary.failed == 0
    assert len(summary.checks) == 4


@pytest.mark.unit
def test_goss_fail_names_ready_check() -> None:
    payload = simulate_goss(
        family="mysql",
        scenario="goss-fail",
        instance_status="STABLE",
        vm_id="vm-1",
    )
    failed = [item["id"] for item in payload["checks"] if item["status"] == "fail"]
    assert payload["failed"] == 1
    assert failed == ["mysql-ping"]
    assert "mysql-ping" in payload["output"]
    summary = parse_goss_output(payload["output"])
    assert summary.failed_ids == ("Command:mysql-ping:exit-status",)
