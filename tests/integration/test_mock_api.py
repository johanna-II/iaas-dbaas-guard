import pytest


@pytest.mark.integration
def test_health(client) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


@pytest.mark.integration
def test_engines(client) -> None:
    payload = client.get("/api/engines").get_json()
    ids = [item["engineId"] for item in payload["engines"]]
    assert ids == [
        "postgres-public",
        "postgres-private",
        "mysql-public",
        "mysql-private",
        "mysql-ha",
    ]


@pytest.mark.integration
def test_scenarios(client) -> None:
    ids = [item["id"] for item in client.get("/api/scenarios").get_json()["scenarios"]]
    assert "goss-fail" in ids
    assert "quota" in ids


@pytest.mark.integration
def test_create_poll_delete(client) -> None:
    created = client.post(
        "/api/dbaas/instances",
        json={"engine": "postgres-public", "instanceName": "it-1", "region": "kr"},
        headers={"X-Mock-Scenario": "ok"},
    )
    assert created.status_code == 201
    instance_id = created.get_json()["instance"]["instanceId"]
    client.get(f"/api/dbaas/instances/{instance_id}/metadata")
    meta = client.get(f"/api/dbaas/instances/{instance_id}/metadata").get_json()["instance"]
    assert meta["instanceStatus"] == "STABLE"
    listed = client.get("/api/iaas/instances").get_json()["servers"]
    assert listed
    deleted = client.delete(f"/api/dbaas/instances/{instance_id}")
    assert deleted.status_code == 200
    missing = client.get(f"/api/dbaas/instances/{instance_id}")
    assert missing.status_code == 404


@pytest.mark.integration
def test_quota(client) -> None:
    response = client.post(
        "/api/dbaas/instances",
        json={"engine": "mysql-public"},
        headers={"X-Mock-Scenario": "quota"},
    )
    assert response.status_code == 429


@pytest.mark.integration
def test_unknown_engine(client) -> None:
    response = client.post("/api/dbaas/instances", json={"engine": "db2"})
    assert response.status_code == 400


@pytest.mark.integration
def test_legacy_alias(client) -> None:
    response = client.post("/api/dbaas/instances", json={"engine": "8018"})
    assert response.status_code == 201
    assert response.get_json()["instance"]["engineId"] == "mysql-ha"


@pytest.mark.integration
def test_goss_validate(client) -> None:
    created = client.post("/api/dbaas/instances", json={"engine": "mysql-ha"}).get_json()
    instance_id = created["instance"]["instanceId"]
    early = client.post("/api/goss/validate", json={"instanceId": instance_id})
    assert early.status_code == 409
    client.get(f"/api/dbaas/instances/{instance_id}/metadata")
    client.get(f"/api/dbaas/instances/{instance_id}/metadata")
    ok = client.post("/api/goss/validate", json={"instanceId": instance_id})
    assert ok.status_code == 200
    assert ok.get_json()["failed"] == 0


@pytest.mark.integration
def test_goss_fail_scenario(client) -> None:
    created = client.post(
        "/api/dbaas/instances",
        json={"engine": "postgres-private"},
        headers={"X-Mock-Scenario": "goss-fail"},
    ).get_json()
    instance_id = created["instance"]["instanceId"]
    client.get(f"/api/dbaas/instances/{instance_id}/metadata")
    client.get(f"/api/dbaas/instances/{instance_id}/metadata")
    failed = client.post("/api/goss/validate", json={"instanceId": instance_id})
    assert failed.get_json()["failed"] == 1


@pytest.mark.integration
def test_iaas_missing_has_no_vm(client) -> None:
    created = client.post(
        "/api/dbaas/instances",
        json={"engine": "mysql-private"},
        headers={"X-Mock-Scenario": "iaas-missing"},
    ).get_json()
    instance_id = created["instance"]["instanceId"]
    client.get(f"/api/dbaas/instances/{instance_id}/metadata")
    meta = client.get(f"/api/dbaas/instances/{instance_id}/metadata").get_json()["instance"]
    assert meta["instanceStatus"] == "STABLE"
    assert meta["vmId"] is None
    assert client.get("/api/iaas/instances").get_json()["servers"] == []


@pytest.mark.integration
def test_provision_fail_status(client) -> None:
    created = client.post(
        "/api/dbaas/instances",
        json={"engine": "postgres-public"},
        headers={"X-Mock-Scenario": "provision-fail"},
    ).get_json()
    instance_id = created["instance"]["instanceId"]
    client.get(f"/api/dbaas/instances/{instance_id}/metadata")
    meta = client.get(f"/api/dbaas/instances/{instance_id}/metadata").get_json()["instance"]
    assert meta["instanceStatus"] == "FAIL_TO_CREATE"


@pytest.mark.integration
def test_connect_fail_status(client) -> None:
    created = client.post(
        "/api/dbaas/instances",
        json={"engine": "postgres-public"},
        headers={"X-Mock-Scenario": "connect-fail"},
    ).get_json()
    instance_id = created["instance"]["instanceId"]
    client.get(f"/api/dbaas/instances/{instance_id}/metadata")
    meta = client.get(f"/api/dbaas/instances/{instance_id}/metadata").get_json()["instance"]
    assert meta["instanceStatus"] == "FAIL_TO_CONNECT"


@pytest.mark.integration
def test_run_ok(client) -> None:
    response = client.post("/api/runs", json={"engine": "postgres-public", "scenario": "ok"})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    fetched = client.get(f"/api/runs/{payload['runId']}")
    assert fetched.status_code == 200


@pytest.mark.integration
def test_run_fail(client) -> None:
    response = client.post("/api/runs", json={"scenario": "goss-fail"})
    assert response.status_code == 409
    assert response.get_json()["ok"] is False


@pytest.mark.integration
def test_run_missing(client) -> None:
    assert client.get("/api/runs/does-not-exist").status_code == 404


@pytest.mark.integration
def test_openapi_served(client) -> None:
    response = client.get("/openapi.yaml")
    assert response.status_code == 200
    assert b"openapi:" in response.data


@pytest.mark.integration
def test_list_instances(client) -> None:
    client.post("/api/dbaas/instances", json={"engine": "mysql-public"})
    listed = client.get("/api/dbaas/instances").get_json()["instances"]
    assert len(listed) == 1


@pytest.mark.integration
def test_get_vm(client) -> None:
    created = client.post("/api/dbaas/instances", json={"engine": "mysql-public"}).get_json()
    instance_id = created["instance"]["instanceId"]
    client.get(f"/api/dbaas/instances/{instance_id}/metadata")
    meta = client.get(f"/api/dbaas/instances/{instance_id}/metadata").get_json()["instance"]
    vm = client.get(f"/api/iaas/instances/{meta['vmId']}")
    assert vm.status_code == 200


@pytest.mark.integration
def test_reset(client) -> None:
    client.post("/api/dbaas/instances", json={"engine": "mysql-public"})
    assert client.post("/api/reset").status_code == 200
    assert client.get("/api/dbaas/instances").get_json()["instances"] == []


@pytest.mark.integration
@pytest.mark.parametrize("engine", ["5633", "5715", "5719", "5726", "8018"])
def test_alias_create(client, engine: str) -> None:
    response = client.post("/api/dbaas/instances", json={"engine": engine})
    assert response.status_code == 201


@pytest.mark.integration
def test_invalid_network(client) -> None:
    response = client.post(
        "/api/dbaas/instances",
        json={"engine": "mysql-public", "networkType": "OVERLAY"},
    )
    assert response.status_code == 400


@pytest.mark.integration
def test_delete_missing(client) -> None:
    assert client.delete("/api/dbaas/instances/missing").status_code == 404


@pytest.mark.integration
def test_get_missing_vm(client) -> None:
    assert client.get("/api/iaas/instances/missing").status_code == 404
