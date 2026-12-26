"""In-memory DBaaS / IaaS state machine."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from mock_server.catalog import resolve_engine

TERMINAL = {"STABLE", "FAIL_TO_CREATE", "FAIL_TO_CONNECT", "DELETED"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class DbaasInstance:
    instance_id: str
    instance_name: str
    engine_id: str
    engine_alias: str
    family: str
    flavor: str
    network_type: str
    region: str
    scenario: str
    status: str = "PENDING"
    progress: str = "CREATING"
    polls: int = 0
    vm_id: str | None = None
    public_ip: str | None = None
    private_ip: str | None = None
    created_at: str = field(default_factory=_now)

    def to_dict(self) -> dict[str, Any]:
        endpoints = []
        if self.public_ip:
            endpoints.append({"type": "PUBLIC", "ipAddress": self.public_ip})
        if self.private_ip:
            endpoints.append({"type": "PRIVATE", "ipAddress": self.private_ip})
        return {
            "instanceId": self.instance_id,
            "instanceName": self.instance_name,
            "engineId": self.engine_id,
            "engineAlias": self.engine_alias,
            "family": self.family,
            "flavor": self.flavor,
            "networkType": self.network_type,
            "region": self.region,
            "scenario": self.scenario,
            "instanceStatus": self.status,
            "progressStatus": self.progress,
            "vmId": self.vm_id,
            "endpoints": endpoints,
            "createdAt": self.created_at,
        }


@dataclass
class IaasVm:
    vm_id: str
    name: str
    dbaas_id: str
    public_ip: str
    private_ip: str
    region: str
    status: str = "ACTIVE"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.vm_id,
            "name": self.name,
            "dbaasInstanceId": self.dbaas_id,
            "status": self.status,
            "region": self.region,
            "addresses": {
                "Default Network": [
                    {"OS-EXT-IPS:type": "floating", "addr": self.public_ip},
                    {"OS-EXT-IPS:type": "fixed", "addr": self.private_ip},
                ]
            },
        }


class Store:
    """Thread-safe mock inventory."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.instances: dict[str, DbaasInstance] = {}
        self.vms: dict[str, IaasVm] = {}
        self.runs: dict[str, dict[str, Any]] = {}
        self._ip_seq = 10

    def reset(self) -> None:
        with self._lock:
            self.instances.clear()
            self.vms.clear()
            self.runs.clear()
            self._ip_seq = 10

    def _next_ips(self) -> tuple[str, str]:
        self._ip_seq += 1
        n = self._ip_seq
        return f"203.0.113.{n}", f"10.0.0.{n}"

    def create_instance(self, body: dict[str, Any], scenario: str) -> DbaasInstance:
        engine_key = str(body.get("engine") or body.get("engineId") or body.get("engineAlias") or "")
        engine = resolve_engine(engine_key)
        if engine is None:
            raise ValueError(f"unknown engine {engine_key!r}")
        instance_id = str(uuid.uuid4())
        name = str(body.get("instanceName") or f"guard-{engine['engineId']}")
        network = str(body.get("networkType") or engine["networkType"])
        flavor = str(body.get("flavor") or body.get("instance_id") or "db.small")
        region = str(body.get("region") or "kr")
        record = DbaasInstance(
            instance_id=instance_id,
            instance_name=name,
            engine_id=str(engine["engineId"]),
            engine_alias=str(engine["alias"]),
            family=str(engine["family"]),
            flavor=flavor,
            network_type=network,
            region=region,
            scenario=scenario,
        )
        with self._lock:
            self.instances[instance_id] = record
        return record

    def get(self, instance_id: str) -> DbaasInstance | None:
        with self._lock:
            return self.instances.get(instance_id)

    def list_instances(self) -> list[DbaasInstance]:
        with self._lock:
            return [item for item in self.instances.values() if item.status != "DELETED"]

    def advance(self, instance_id: str) -> DbaasInstance | None:
        with self._lock:
            record = self.instances.get(instance_id)
            if record is None or record.status in TERMINAL:
                return record
            record.polls += 1
            scenario = record.scenario
            if scenario == "provision-fail" and record.polls >= 2:
                record.status = "FAIL_TO_CREATE"
                record.progress = "NONE"
                return record
            if scenario == "connect-fail" and record.polls >= 2:
                record.status = "FAIL_TO_CONNECT"
                record.progress = "NONE"
                return record
            needed = 5 if scenario == "slow" else 2
            if record.polls < needed:
                record.status = "PROVISIONING"
                record.progress = "CREATING"
                return record
            record.status = "STABLE"
            record.progress = "NONE"
            if scenario != "iaas-missing" and record.vm_id is None:
                public_ip, private_ip = self._next_ips()
                vm_id = str(uuid.uuid4())
                record.vm_id = vm_id
                record.public_ip = public_ip
                record.private_ip = private_ip
                self.vms[vm_id] = IaasVm(
                    vm_id=vm_id,
                    name=f"vm-for-{record.instance_name}",
                    dbaas_id=record.instance_id,
                    public_ip=public_ip,
                    private_ip=private_ip,
                    region=record.region,
                )
            return record

    def delete(self, instance_id: str) -> bool:
        with self._lock:
            record = self.instances.get(instance_id)
            if record is None:
                return False
            record.status = "DELETED"
            record.progress = "NONE"
            if record.vm_id and record.vm_id in self.vms:
                del self.vms[record.vm_id]
            return True

    def list_vms(self) -> list[IaasVm]:
        with self._lock:
            return list(self.vms.values())

    def get_vm(self, vm_id: str) -> IaasVm | None:
        with self._lock:
            return self.vms.get(vm_id)

    def find_vm_by_ip(self, ip: str) -> IaasVm | None:
        with self._lock:
            for vm in self.vms.values():
                if ip in {vm.public_ip, vm.private_ip}:
                    return vm
            return None

    def save_run(self, run_id: str, payload: dict[str, Any]) -> None:
        with self._lock:
            self.runs[run_id] = payload

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self.runs.get(run_id)


STORE = Store()
