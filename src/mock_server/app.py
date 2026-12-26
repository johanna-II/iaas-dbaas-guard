"""Flask mock IaaS / DBaaS API."""

from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, request
from flask_cors import CORS

from mock_server.catalog import (
    ENGINES,
    FLAVORS,
    REGIONS,
    SCENARIOS,
    resolve_engine,
    scenario_ids,
)
from mock_server.store import STORE, Store

SPEC_CANDIDATES = (
    Path(__file__).resolve().parents[2] / "docs" / "openapi" / "guard-api.yaml",
    Path(__file__).resolve().parents[2] / "web" / "public" / "openapi.yaml",
)

VALID_SCENARIOS = scenario_ids()


def _header(ok: bool, message: str, code: int = 0) -> dict[str, Any]:
    return {
        "isSuccessful": ok,
        "resultCode": 0 if ok else code,
        "resultMessage": message,
    }


def _scenario() -> str:
    raw = (
        request.headers.get("X-Mock-Scenario")
        or request.args.get("scenario")
        or (request.get_json(silent=True) or {}).get("scenario")
        or "ok"
    )
    value = str(raw).strip() or "ok"
    if value not in VALID_SCENARIOS:
        return "ok"
    return value


def _read_spec() -> str | None:
    for path in SPEC_CANDIDATES:
        if path.exists():
            return path.read_text(encoding="utf-8")
    return None


def create_app(store: Store | None = None) -> Flask:
    app = Flask(__name__)
    CORS(app)
    inventory = store or STORE

    @app.get("/health")
    @app.get("/api/health")
    def health() -> Any:
        return jsonify({"status": "ok", "service": "iaas-dbaas-guard-mock", "mode": "mock"})

    @app.get("/api/engines")
    @app.get("/engines")
    def engines() -> Any:
        return jsonify({"engines": ENGINES, "regions": REGIONS, "flavors": FLAVORS})

    @app.get("/api/scenarios")
    @app.get("/scenarios")
    def scenarios() -> Any:
        return jsonify({"scenarios": SCENARIOS})

    @app.get("/api/tempest/catalog")
    def tempest_catalog() -> Any:
        from guard.mock_tempest import catalog_payload

        return jsonify(catalog_payload())

    @app.post("/api/tempest/validate")
    def tempest_validate() -> Any:
        from guard.mock_tempest import simulate_tempest

        simulated = simulate_tempest(scenario=_scenario())
        failed = int(simulated["failed"])
        return jsonify(
            {
                "header": _header(failed == 0, "SUCCESS" if failed == 0 else "tempest mock failed"),
                **simulated,
            }
        )

    @app.post("/api/identity/tokens")
    def identity_tokens() -> Any:
        from guard.mock_tempest import MOCK_TEMPEST_NOTE

        scenario = _scenario()
        if scenario == "tempest-fail":
            return (
                jsonify(
                    {
                        "header": _header(False, "token rejected", 401),
                        "simulated": True,
                        "cloud": False,
                        "note": MOCK_TEMPEST_NOTE,
                    }
                ),
                401,
            )
        return jsonify(
            {
                "header": _header(True, "SUCCESS"),
                "token": {"id": "mock-token", "expires": "mock"},
                "simulated": True,
                "cloud": False,
                "note": MOCK_TEMPEST_NOTE,
            }
        )

    @app.get("/api/network")
    def network_api() -> Any:
        from guard.mock_tempest import MOCK_TEMPEST_NOTE

        return jsonify(
            {
                "header": _header(True, "SUCCESS"),
                "networks": [{"id": "mock-net", "name": "Default Network"}],
                "simulated": True,
                "cloud": False,
                "note": MOCK_TEMPEST_NOTE,
            }
        )

    @app.post("/api/dbaas/instances")
    @app.post("/dbaas/instances")
    def create_dbaas() -> Any:
        scenario = _scenario()
        if scenario == "quota":
            return (
                jsonify({"header": _header(False, "quota exceeded", 429), "error": "quota"}),
                429,
            )
        body = request.get_json(silent=True) or {}
        engine_key = str(body.get("engine") or body.get("engineId") or body.get("engineAlias") or "")
        if resolve_engine(engine_key) is None:
            return jsonify({"header": _header(False, "unknown engine", 400), "error": "unknown engine"}), 400
        if body.get("networkType") not in {None, "PUBLIC", "PRIVATE"}:
            return jsonify({"header": _header(False, "invalid networkType", 400)}), 400
        record = inventory.create_instance(body, scenario)
        return jsonify({"header": _header(True, "SUCCESS"), "instance": record.to_dict()}), 201

    @app.get("/api/dbaas/instances")
    @app.get("/dbaas/instances")
    def list_dbaas() -> Any:
        items = [item.to_dict() for item in inventory.list_instances()]
        return jsonify({"header": _header(True, "SUCCESS"), "instances": items})

    @app.get("/api/dbaas/instances/<instance_id>")
    @app.get("/dbaas/instances/<instance_id>")
    def get_dbaas(instance_id: str) -> Any:
        record = inventory.get(instance_id)
        if record is None or record.status == "DELETED":
            return jsonify({"header": _header(False, "not found", 404)}), 404
        return jsonify({"header": _header(True, "SUCCESS"), "instance": record.to_dict()})

    @app.get("/api/dbaas/instances/<instance_id>/metadata")
    @app.get("/dbaas/instances/<instance_id>/metadata")
    def metadata(instance_id: str) -> Any:
        record = inventory.advance(instance_id)
        if record is None or record.status == "DELETED":
            return jsonify({"header": _header(False, "not found", 404)}), 404
        if record.scenario == "slow":
            time.sleep(0.01)
        return jsonify({"header": _header(True, "SUCCESS"), "instance": record.to_dict()})

    @app.delete("/api/dbaas/instances/<instance_id>")
    @app.delete("/dbaas/instances/<instance_id>")
    def delete_dbaas(instance_id: str) -> Any:
        deleted = inventory.delete(instance_id)
        if not deleted:
            return jsonify({"header": _header(False, "not found", 404)}), 404
        return jsonify({"header": _header(True, "SUCCESS"), "deleted": True})

    @app.get("/api/iaas/instances")
    @app.get("/iaas/instances")
    def list_iaas() -> Any:
        servers = [vm.to_dict() for vm in inventory.list_vms()]
        return jsonify({"header": _header(True, "SUCCESS"), "servers": servers})

    @app.get("/api/iaas/instances/<vm_id>")
    @app.get("/iaas/instances/<vm_id>")
    def get_iaas(vm_id: str) -> Any:
        vm = inventory.get_vm(vm_id)
        if vm is None:
            return jsonify({"header": _header(False, "not found", 404)}), 404
        return jsonify({"header": _header(True, "SUCCESS"), "server": vm.to_dict()})

    @app.post("/api/goss/validate")
    @app.post("/goss/validate")
    def goss_validate() -> Any:
        body = request.get_json(silent=True) or {}
        instance_id = str(body.get("instanceId") or "")
        record = inventory.get(instance_id)
        if record is None or record.status == "DELETED":
            return jsonify({"header": _header(False, "not found", 404)}), 404
        if record.status != "STABLE":
            return jsonify({"header": _header(False, "instance is not STABLE", 409)}), 409
        if record.scenario == "iaas-missing" or record.vm_id is None:
            return jsonify({"header": _header(False, "iaas vm missing", 409)}), 409
        from guard.mock_goss import simulate_goss

        simulated = simulate_goss(
            family=record.family,
            scenario=record.scenario,
            instance_status=record.status,
            vm_id=record.vm_id,
        )
        failed = int(simulated["failed"])
        return jsonify(
            {
                "header": _header(failed == 0, "SUCCESS" if failed == 0 else "goss failed"),
                **simulated,
            }
        )

    @app.post("/api/runs")
    @app.post("/runs")
    def create_run() -> Any:
        from guard.lifecycle import run_cycle
        from guard.models import RunRequest

        body = request.get_json(silent=True) or {}
        scenario = str(body.get("scenario") or _scenario())
        req = RunRequest(
            engine=str(body.get("engine") or "postgres-public"),
            region=str(body.get("region") or "kr"),
            flavor=str(body.get("flavor") or "db.small"),
            network_type=body.get("networkType"),
            scenario=scenario,
            mode="mock",
            timeout_s=float(body.get("timeout") or 8),
            poll_interval_s=0.01,
        )
        result = run_cycle(req, base_url=request.url_root.rstrip("/"), store=inventory)
        run_id = str(uuid.uuid4())
        payload = {"runId": run_id, **result.to_dict()}
        inventory.save_run(run_id, payload)
        status = 200 if result.ok else 409
        return jsonify(payload), status

    @app.get("/api/runs/<run_id>")
    @app.get("/runs/<run_id>")
    def get_run(run_id: str) -> Any:
        payload = inventory.get_run(run_id)
        if payload is None:
            return jsonify({"error": "not found"}), 404
        return jsonify(payload)

    @app.get("/openapi.yaml")
    @app.get("/api/openapi.yaml")
    def openapi() -> Any:
        spec = _read_spec()
        if spec is None:
            return jsonify({"error": "OpenAPI not available"}), 404
        return Response(spec, mimetype="application/yaml")

    @app.post("/api/reset")
    def reset() -> Any:
        inventory.reset()
        return jsonify({"ok": True})

    return app


app = create_app()
