"""DBaaS lifecycle, IaaS VM match, goss guest checks, then cleanup."""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable
from typing import Any

from guard.client import GuardClient
from guard.config import validate_request_fields
from guard.engines import resolve_engine
from guard.exceptions import (
    ConfigError,
    ConnectError,
    GossError,
    GuardError,
    IaasMissingError,
    ProvisionError,
    QuotaError,
    TempestError,
    TimeoutExceeded,
)
from guard.goss_result import parse_goss_output
from guard.mock_goss import MOCK_GOSS_NOTE, simulate_goss, spec_for_family
from guard.mock_tempest import CONF_REL, MOCK_TEMPEST_NOTE, SPEC_REL, simulate_tempest
from guard.models import RunRequest, RunResult, Step
from guard.tempest_live import SKIP_TEMPEST_NOTE

LIFECYCLE_EXPECTED = {
    "tempest-api": "Tempest API checks pass",
    "create-dbaas": "instance created",
    "wait-stable": "STABLE",
    "find-vm": "VM found",
    "goss-validate": "Failed: 0",
    "cleanup": "instance and VM deleted",
}

RAIL_STEPS = (
    "tempest-api",
    "create-dbaas",
    "wait-stable",
    "find-vm",
    "goss-validate",
)


def _step(
    name: str,
    status: str,
    detail: str,
    started: float,
    expected: str | None = None,
    actual: str | None = None,
) -> Step:
    return Step(
        name=name,
        status=status,
        detail=detail,
        elapsed_ms=int((time.perf_counter() - started) * 1000),
        expected=expected if expected is not None else LIFECYCLE_EXPECTED.get(name, ""),
        actual=actual if actual is not None else detail,
    )


def _skip(name: str, reason: str) -> Step:
    return Step(
        name=name,
        status="skip",
        detail=reason,
        expected=LIFECYCLE_EXPECTED.get(name, ""),
        actual=reason,
    )


def _floating_ip(server: dict[str, Any]) -> str | None:
    addresses = server.get("addresses", {})
    network = addresses.get("Default Network", [])
    for item in network:
        if item.get("OS-EXT-IPS:type") == "floating":
            addr = item.get("addr")
            return str(addr) if addr else None
    return None


def wait_for_stable(
    poll: Callable[[], dict[str, Any]],
    timeout_s: float,
    interval_s: float,
) -> dict[str, Any]:
    """Poll metadata until STABLE or a terminal failure."""
    deadline = time.monotonic() + timeout_s
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        last = poll()
        status = str(last.get("instanceStatus") or "")
        progress = str(last.get("progressStatus") or "")
        if status == "STABLE" and progress == "NONE":
            return last
        if status == "FAIL_TO_CREATE":
            raise ProvisionError("dbaas instance FAIL_TO_CREATE")
        if status == "FAIL_TO_CONNECT":
            raise ConnectError("dbaas instance FAIL_TO_CONNECT")
        time.sleep(interval_s)
    raise TimeoutExceeded(f"timed out waiting for STABLE; last={last.get('instanceStatus')}")


def match_reason(server: dict[str, Any], public_ip: str | None, dbaas_id: str) -> str:
    """Explain why this IaaS VM was chosen for the DBaaS instance."""
    if server.get("dbaasInstanceId") == dbaas_id:
        return "IaaS VM dbaasInstanceId matched the DBaaS instanceId"
    if public_ip and _floating_ip(server) == public_ip:
        return "IaaS VM floating IP matched the DBaaS public endpoint"
    return "IaaS VM matched the DBaaS dependency"


def find_vm(servers: list[dict[str, Any]], public_ip: str | None, dbaas_id: str) -> dict[str, Any]:
    """Match the IaaS VM that belongs to the DBaaS instance."""
    for server in servers:
        if server.get("dbaasInstanceId") == dbaas_id:
            return server
        if public_ip and _floating_ip(server) == public_ip:
            return server
    raise IaasMissingError("no IaaS VM matched the DBaaS dependency")


class InProcessClient:
    """Talk to the mock store without HTTP. Used by CLI mock mode."""

    def __init__(self, store: Any, scenario: str) -> None:
        self.store = store
        self.scenario = scenario

    def create_dbaas(self, body: dict[str, Any]) -> dict[str, Any]:
        if self.scenario == "quota":
            raise QuotaError("dbaas quota exceeded")
        record = self.store.create_instance(body, self.scenario)
        payload = record.to_dict()
        if not isinstance(payload, dict):
            raise GuardError("invalid create payload")
        return payload

    def metadata(self, instance_id: str) -> dict[str, Any]:
        record = self.store.advance(instance_id)
        if record is None:
            raise GuardError("dbaas instance not found")
        payload = record.to_dict()
        if not isinstance(payload, dict):
            raise GuardError("invalid metadata payload")
        return payload

    def list_vms(self) -> list[dict[str, Any]]:
        return [vm.to_dict() for vm in self.store.list_vms()]

    def validate_tempest(self) -> dict[str, Any]:
        return simulate_tempest(scenario=self.scenario)

    def validate_goss(self, instance_id: str) -> dict[str, Any]:
        record = self.store.get(instance_id)
        if record is None:
            raise GuardError("dbaas instance not found")
        if record.status != "STABLE":
            raise GuardError("instance is not STABLE")
        if record.scenario == "iaas-missing" or record.vm_id is None:
            raise IaasMissingError("iaas vm missing")
        return simulate_goss(
            family=record.family,
            scenario=record.scenario,
            instance_status=record.status,
            vm_id=record.vm_id,
        )

    def delete_dbaas(self, instance_id: str) -> None:
        self.store.delete(instance_id)


def _lane(
    status: str,
    *,
    mode: str,
    failed: int | None,
    simulated: bool,
    note: str,
) -> dict[str, Any]:
    return {
        "status": status,
        "mode": mode,
        "failed": failed,
        "simulated": simulated,
        "note": note,
    }


def _set_lanes(result: RunResult) -> None:
    tempest_status = "skip"
    goss_status = "skip"
    if result.tempest_failed is None and result.tempest_mode == "skipped":
        tempest_status = "skip"
    elif result.tempest_failed:
        tempest_status = "fail"
    elif result.tempest_checks:
        tempest_status = "pass"
    if result.goss_failed is None and not result.goss_checks:
        goss_status = "skip"
    elif result.goss_failed:
        goss_status = "fail"
    elif result.goss_checks:
        goss_status = "pass"
    result.lanes = {
        "tempest": _lane(
            tempest_status,
            mode=result.tempest_mode or "mock-simulated",
            failed=result.tempest_failed,
            simulated=result.tempest_simulated,
            note=result.tempest_note,
        ),
        "goss": _lane(
            goss_status,
            mode=result.goss_mode or "mock-simulated",
            failed=result.goss_failed,
            simulated=result.goss_simulated,
            note=result.goss_note,
        ),
    }


def _apply_tempest(result: RunResult, payload: dict[str, Any]) -> None:
    checks = payload.get("checks")
    result.tempest_spec = str(payload.get("spec") or SPEC_REL)
    result.tempest_conf = str(payload.get("conf") or CONF_REL)
    result.tempest_failed = int(payload.get("failed") or 0)
    if isinstance(checks, list):
        result.tempest_checks = [item for item in checks if isinstance(item, dict)]
    result.tempest_simulated = bool(payload.get("simulated", result.mode == "mock"))
    result.tempest_mode = str(
        payload.get("mode")
        or ("mock-simulated" if result.tempest_simulated else "live")
    )
    result.tempest_note = str(
        payload.get("note") or (MOCK_TEMPEST_NOTE if result.tempest_simulated else "")
    )


def _failed_tempest_names(result: RunResult) -> str:
    names = [str(item.get("id")) for item in result.tempest_checks if item.get("status") == "fail"]
    return ", ".join(names)


def _apply_goss(result: RunResult, goss: dict[str, Any], family: str) -> None:
    output = str(goss.get("output") or "")
    summary = parse_goss_output(output)
    result.goss_failed = summary.failed
    result.goss_output = summary.raw
    result.goss_spec = str(goss.get("spec") or spec_for_family(family))
    checks = goss.get("checks")
    if isinstance(checks, list) and checks:
        result.goss_checks = [item for item in checks if isinstance(item, dict)]
    elif summary.checks:
        result.goss_checks = [
            {
                "id": item.id,
                "title": item.title,
                "spec": result.goss_spec,
                "expected": item.expected,
                "actual": item.actual,
                "status": item.status,
            }
            for item in summary.checks
        ]
    result.goss_simulated = bool(goss.get("simulated", result.mode == "mock"))
    result.goss_mode = "mock-simulated" if result.goss_simulated else "live"
    result.goss_note = str(goss.get("note") or (MOCK_GOSS_NOTE if result.goss_simulated else ""))


def _failed_check_names(result: RunResult) -> str:
    names = [str(item.get("id")) for item in result.goss_checks if item.get("status") == "fail"]
    return ", ".join(names)


def _execute(
    client: Any,
    request: RunRequest,
    engine_id: str,
    alias: str,
    network: str,
    family: str,
    engine_port: int,
) -> RunResult:
    result = RunResult(
        ok=False,
        mode=request.mode,
        scenario=request.scenario,
        engine=engine_id,
        engine_alias=alias,
        region=request.region,
        flavor=request.flavor,
        network_type=network,
        family=family,
        engine_port=engine_port,
        goss_spec=spec_for_family(family),
        goss_mode="mock-simulated" if request.mode == "mock" else "live",
        goss_simulated=request.mode == "mock",
        goss_note=MOCK_GOSS_NOTE if request.mode == "mock" else "",
        tempest_spec=SPEC_REL,
        tempest_conf=CONF_REL,
        tempest_mode="mock-simulated" if request.mode == "mock" else "skipped",
        tempest_note=MOCK_TEMPEST_NOTE if request.mode == "mock" else SKIP_TEMPEST_NOTE,
        tempest_simulated=request.mode == "mock",
    )
    instance_id: str | None = None
    recorded: set[str] = set()
    try:
        started = time.perf_counter()
        tempest = client.validate_tempest()
        _apply_tempest(result, tempest)
        failed_tempest = _failed_tempest_names(result)
        if result.tempest_failed:
            detail = f"Failed: {result.tempest_failed}"
            if failed_tempest:
                detail = f"{detail} ({failed_tempest})"
            result.steps.append(_step("tempest-api", "fail", detail, started, actual=detail))
            recorded.add("tempest-api")
            raise TempestError(detail if failed_tempest else f"tempest Failed: {result.tempest_failed}")
        result.steps.append(
            _step("tempest-api", "pass", "Tempest API checks pass", started, actual="Tempest API checks pass")
        )
        recorded.add("tempest-api")

        started = time.perf_counter()
        name = f"guard-{engine_id}-{uuid.uuid4().hex[:6]}"
        try:
            created = client.create_dbaas(
                {
                    "instanceName": name,
                    "engine": engine_id,
                    "flavor": request.flavor,
                    "networkType": network,
                    "region": request.region,
                }
            )
        except QuotaError:
            result.steps.append(
                _step("create-dbaas", "fail", "HTTP 429 quota exceeded", started, actual="HTTP 429")
            )
            recorded.add("create-dbaas")
            raise
        instance_id = str(created["instanceId"])
        result.dbaas_id = instance_id
        result.dbaas_name = str(created.get("instanceName") or name)
        result.steps.append(_step("create-dbaas", "pass", instance_id, started, actual="instance created"))
        recorded.add("create-dbaas")

        started = time.perf_counter()
        try:
            stable = wait_for_stable(
                lambda: client.metadata(instance_id),
                timeout_s=request.timeout_s,
                interval_s=request.poll_interval_s,
            )
        except (ProvisionError, ConnectError, TimeoutExceeded) as exc:
            status = "unknown"
            try:
                status = str(client.metadata(instance_id).get("instanceStatus") or status)
            except GuardError:
                status = str(exc)
            result.dbaas_status = status if status != "unknown" else None
            result.steps.append(_step("wait-stable", "fail", str(exc), started, actual=status))
            recorded.add("wait-stable")
            raise
        result.dbaas_status = str(stable.get("instanceStatus"))
        endpoints = {item["type"]: item["ipAddress"] for item in stable.get("endpoints", [])}
        result.public_ip = endpoints.get("PUBLIC")
        result.private_ip = endpoints.get("PRIVATE")
        result.steps.append(_step("wait-stable", "pass", result.dbaas_status or "", started, actual="STABLE"))
        recorded.add("wait-stable")

        started = time.perf_counter()
        try:
            vm = find_vm(client.list_vms(), result.public_ip, instance_id)
        except IaasMissingError:
            result.steps.append(_step("find-vm", "fail", "missing", started, actual="missing"))
            recorded.add("find-vm")
            raise
        result.vm_id = str(vm.get("id"))
        result.match_reason = match_reason(vm, result.public_ip, instance_id)
        result.steps.append(_step("find-vm", "pass", result.vm_id, started, actual=result.match_reason))
        recorded.add("find-vm")

        started = time.perf_counter()
        goss = client.validate_goss(instance_id)
        _apply_goss(result, goss, family)
        failed_names = _failed_check_names(result)
        if result.goss_failed:
            detail = f"Failed: {result.goss_failed}"
            if failed_names:
                detail = f"{detail} ({failed_names})"
            result.steps.append(_step("goss-validate", "fail", detail, started, actual=detail))
            recorded.add("goss-validate")
            raise GossError(detail if failed_names else f"goss Failed: {result.goss_failed}")
        result.steps.append(_step("goss-validate", "pass", "Failed: 0", started, actual="Failed: 0"))
        recorded.add("goss-validate")
        result.ok = True
        return result
    except (
        TempestError,
        ProvisionError,
        ConnectError,
        QuotaError,
        IaasMissingError,
        GossError,
        TimeoutExceeded,
        GuardError,
        ConfigError,
    ) as exc:
        result.error = str(exc)
        if instance_id and result.dbaas_status is None:
            try:
                result.dbaas_status = str(client.metadata(instance_id).get("instanceStatus"))
            except GuardError:
                pass
        return result
    finally:
        for name in RAIL_STEPS:
            if name not in recorded:
                result.steps.append(_skip(name, "skipped after earlier stop"))
        started = time.perf_counter()
        if instance_id:
            try:
                client.delete_dbaas(instance_id)
                result.cleaned_up = True
                result.steps.append(
                    _step("cleanup", "pass", instance_id, started, actual="instance and VM deleted")
                )
            except Exception as exc:  # noqa: BLE001 - cleanup must not hide the original error
                result.cleaned_up = False
                result.steps.append(_step("cleanup", "fail", str(exc), started, actual=str(exc)))
        else:
            result.cleaned_up = True
            result.steps.append(
                _step("cleanup", "skip", "nothing created", started, actual="nothing created")
            )
        _set_lanes(result)


def run_cycle(
    request: RunRequest,
    base_url: str | None = None,
    store: Any | None = None,
    client: Any | None = None,
) -> RunResult:
    """Run one mock or live cycle."""
    validate_request_fields(
        engine=request.engine,
        region=request.region,
        flavor=request.flavor,
        scenario=request.scenario,
        network_type=request.network_type,
        mode=request.mode,
        target=request.target,
    )
    engine = resolve_engine(request.engine)
    network = request.network_type or engine.network_type

    if request.mode == "live":
        if request.target == "gcp":
            from guard.live.gcp import run_gcp_cycle

            return run_gcp_cycle(request, engine.engine_id, engine.alias, network)
        from guard.live.docker import run_docker_cycle

        return run_docker_cycle(request, engine.engine_id, engine.alias, network)

    if client is None:
        if store is not None:
            client = InProcessClient(store, request.scenario)
        elif base_url:
            client = GuardClient(base_url, scenario=request.scenario)
        else:
            from mock_server.store import Store

            client = InProcessClient(Store(), request.scenario)
    return _execute(
        client,
        request,
        engine.engine_id,
        engine.alias,
        network,
        engine.family,
        engine.port,
    )
