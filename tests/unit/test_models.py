import pytest

from guard.models import RunRequest, RunResult, Step


@pytest.mark.unit
def test_run_request_defaults() -> None:
    req = RunRequest()
    assert req.mode == "mock"
    assert req.scenario == "ok"
    assert req.to_dict()["engine"] == "postgres-public"


@pytest.mark.unit
def test_run_result_dict() -> None:
    result = RunResult(
        ok=True,
        mode="mock",
        scenario="ok",
        engine="mysql-ha",
        engine_alias="8018",
        region="kr",
        flavor="db.small",
        network_type="PUBLIC",
        steps=[Step(name="create-dbaas", status="ok")],
    )
    payload = result.to_dict()
    assert payload["ok"] is True
    assert payload["steps"][0]["name"] == "create-dbaas"


@pytest.mark.unit
def test_step_elapsed() -> None:
    step = Step(name="wait-stable", status="ok", elapsed_ms=12)
    assert step.to_dict()["elapsed_ms"] == 12
