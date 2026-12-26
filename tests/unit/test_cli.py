import json

import pytest

from guard.cli import main


@pytest.mark.unit
def test_engines_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["engines"]) == 0
    out = capsys.readouterr().out
    assert "postgres-public" in out
    assert "alias=5633" in out


@pytest.mark.unit
def test_scenarios_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["scenarios"]) == 0
    out = capsys.readouterr().out
    assert "goss-fail" in out
    assert "quota" in out


@pytest.mark.unit
def test_run_mock_ok(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "--mode", "mock", "--engine", "mysql-public"]) == 0
    out = capsys.readouterr().out
    assert "RESULT: PASS" in out
    assert "Failed: 0" in out


@pytest.mark.unit
def test_run_mock_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "--mode", "mock", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["goss_failed"] == 0


@pytest.mark.unit
def test_run_provision_fail() -> None:
    assert main(["run", "--mode", "mock", "--scenario", "provision-fail"]) == 2


@pytest.mark.unit
def test_oci_rejected() -> None:
    assert main(["run", "--mode", "live", "--target", "oci"]) == 2
