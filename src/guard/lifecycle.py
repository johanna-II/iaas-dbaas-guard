"""Create DBaaS, wait for STABLE, find the VM, validate with goss, clean up."""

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
    TimeoutExceeded,
)
from guard.goss_result import parse_goss_output
from guard.models import RunRequest, RunResult, Step


def _step(name: str, status: str, detail: str, started: float) -> Step:
    return Step(
        name=name,
        status=status,
        detail=detail,
        elapsed_ms=int((time.perf_counter() - started) * 1000),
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

    def validate_goss(self, instance_id: str) -> dict[str, Any]:
        record = self.store.get(instance_id)
        if record is None:
            raise GuardError("dbaas instance not found")
        if record.status != "STABLE":
            raise GuardError("instance is not STABLE")
        if record.scenario == "iaas-missing" or record.vm_id is None:
            raise IaasMissingError("iaas vm missing")
        failed = 1 if record.scenario == "goss-fail" else 0
        output = (
            f"Command: {record.family} dependency: exit-status: {'1' if failed else '0'}\n"
            f"Count: 4, Failed: {failed}, Skipped: 0\n"
        )
        return {"failed": failed, "count": 4, "output": output, "vmId": record.vm_id}

    def delete_dbaas(self, instance_id: str) -> None:
        self.store.delete(instance_id)


def _execute(client: Any, request: RunRequest, engine_id: str, alias: str, network: str) -> RunResult:
    result = RunResult(
        ok=False,
        mode=request.mode,
        scenario=request.scenario,
        engine=engine_id,
        engine_alias=alias,
        region=request.region,
        flavor=request.flavor,
        network_type=network,
    )
    instance_id: str | None = None
    try:
        started = time.perf_counter()
        name = f"guard-{engine_id}-{uuid.uuid4().hex[:6]}"
        created = client.create_dbaas(
            {
                "instanceName": name,
                "engine": engine_id,
                "flavor": request.flavor,
                "networkType": network,
                "region": request.region,
            }
        )
        instance_id = str(created["instanceId"])
        result.dbaas_id = instance_id
        result.dbaas_name = str(created.get("instanceName") or name)
        result.steps.append(_step("create-dbaas", "ok", instance_id, started))

        started = time.perf_counter()
        stable = wait_for_stable(
            lambda: client.metadata(instance_id),
            timeout_s=request.timeout_s,
            interval_s=request.poll_interval_s,
        )
        result.dbaas_status = str(stable.get("instanceStatus"))
        endpoints = {item["type"]: item["ipAddress"] for item in stable.get("endpoints", [])}
        result.public_ip = endpoints.get("PUBLIC")
        result.private_ip = endpoints.get("PRIVATE")
        result.steps.append(_step("wait-stable", "ok", result.dbaas_status or "", started))

        started = time.perf_counter()
        vm = find_vm(client.list_vms(), result.public_ip, instance_id)
        result.vm_id = str(vm.get("id"))
        result.steps.append(_step("find-vm", "ok", result.vm_id, started))

        started = time.perf_counter()
        goss = client.validate_goss(instance_id)
        summary = parse_goss_output(str(goss.get("output") or ""))
        result.goss_failed = summary.failed
        result.goss_output = summary.raw
        if summary.failed:
            raise GossError(f"goss Failed: {summary.failed}")
        result.steps.append(_step("goss-validate", "ok", "Failed: 0", started))
        result.ok = True
        return result
    except (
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
        result.steps.append(Step(name="error", status="fail", detail=str(exc)))
        if instance_id and result.dbaas_status is None:
            try:
                result.dbaas_status = str(client.metadata(instance_id).get("instanceStatus"))
            except GuardError:
                pass
        return result
    finally:
        started = time.perf_counter()
        if instance_id:
            try:
                client.delete_dbaas(instance_id)
                result.cleaned_up = True
                result.steps.append(_step("cleanup", "ok", instance_id, started))
            except Exception as exc:  # noqa: BLE001 - cleanup must not hide the original error
                result.cleaned_up = False
                result.steps.append(Step(name="cleanup", status="fail", detail=str(exc)))
        else:
            result.cleaned_up = True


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
    return _execute(client, request, engine.engine_id, engine.alias, network)
