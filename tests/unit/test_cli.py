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
    assert "tempest-fail" in out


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
    assert payload["tempest_failed"] == 0
    assert payload["lanes"]["tempest"]["status"] == "pass"
    assert payload["lanes"]["goss"]["status"] == "pass"


@pytest.mark.unit
def test_run_provision_fail() -> None:
    assert main(["run", "--mode", "mock", "--scenario", "provision-fail"]) == 2


@pytest.mark.unit
def test_oci_rejected() -> None:
    assert main(["run", "--mode", "live", "--target", "oci"]) == 2


@pytest.mark.unit
def test_gcp_live_without_host(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GUARD_GCP_HOST", raising=False)
    monkeypatch.setenv("GUARD_GCP_USER", "sample-user")
    assert main(["run", "--mode", "live", "--target", "gcp"]) == 2
    err = capsys.readouterr().out
    assert "GUARD_GCP_HOST" in err or "RESULT: FAIL" in err


@pytest.mark.unit
def test_tempest_preflight(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["tempest-preflight"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["creates_resources"] is False
    assert payload["cloud"] is False
    assert code in {0, 1}
