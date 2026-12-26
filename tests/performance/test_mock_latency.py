import time

import pytest

from guard.lifecycle import run_cycle
from guard.models import RunRequest
from mock_server.app import create_app
from mock_server.store import Store


@pytest.mark.performance
def test_health_latency() -> None:
    client = create_app(Store()).test_client()
    started = time.perf_counter()
    for _ in range(50):
        assert client.get("/health").status_code == 200
    elapsed = time.perf_counter() - started
    assert elapsed < 2.0


@pytest.mark.performance
def test_create_latency() -> None:
    client = create_app(Store()).test_client()
    started = time.perf_counter()
    for i in range(30):
        response = client.post("/api/dbaas/instances", json={"engine": "mysql-public", "instanceName": f"p{i}"})
        assert response.status_code == 201
    assert time.perf_counter() - started < 2.0


@pytest.mark.performance
def test_cycle_latency() -> None:
    started = time.perf_counter()
    result = run_cycle(RunRequest(timeout_s=5, poll_interval_s=0), store=Store())
    assert result.ok
    assert time.perf_counter() - started < 1.0


@pytest.mark.performance
def test_engine_catalog_latency() -> None:
    client = create_app(Store()).test_client()
    started = time.perf_counter()
    for _ in range(40):
        assert client.get("/api/engines").status_code == 200
    assert time.perf_counter() - started < 2.0


@pytest.mark.performance
def test_metadata_poll_latency() -> None:
    app_client = create_app(Store()).test_client()
    instance_id = app_client.post("/api/dbaas/instances", json={"engine": "postgres-public"}).get_json()["instance"]["instanceId"]
    started = time.perf_counter()
    for _ in range(20):
        app_client.get(f"/api/dbaas/instances/{instance_id}/metadata")
    assert time.perf_counter() - started < 2.0


@pytest.mark.performance
def test_run_endpoint_latency() -> None:
    client = create_app(Store()).test_client()
    started = time.perf_counter()
    response = client.post("/api/runs", json={"engine": "mysql-ha"})
    assert response.status_code == 200
    assert time.perf_counter() - started < 1.5


@pytest.mark.performance
def test_list_latency() -> None:
    store = Store()
    client = create_app(store).test_client()
    for i in range(25):
        client.post("/api/dbaas/instances", json={"engine": "postgres-public", "instanceName": f"n{i}"})
    started = time.perf_counter()
    payload = client.get("/api/dbaas/instances").get_json()
    assert len(payload["instances"]) == 25
    assert time.perf_counter() - started < 0.5


@pytest.mark.performance
def test_scenario_catalog_latency() -> None:
    client = create_app(Store()).test_client()
    started = time.perf_counter()
    for _ in range(40):
        assert client.get("/api/scenarios").status_code == 200
    assert time.perf_counter() - started < 2.0


@pytest.mark.performance
def test_goss_validate_latency() -> None:
    client = create_app(Store()).test_client()
    instance_id = client.post("/api/dbaas/instances", json={"engine": "mysql-public"}).get_json()["instance"]["instanceId"]
    client.get(f"/api/dbaas/instances/{instance_id}/metadata")
    client.get(f"/api/dbaas/instances/{instance_id}/metadata")
    started = time.perf_counter()
    for _ in range(20):
        assert client.post("/api/goss/validate", json={"instanceId": instance_id}).status_code == 200
    assert time.perf_counter() - started < 2.0
