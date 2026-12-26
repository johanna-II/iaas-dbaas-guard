"""HTTP client used by both mock and (later) cloud adapters."""

from __future__ import annotations

from typing import Any

import requests

from guard.exceptions import GuardError, QuotaError
from guard.redact import redact


class GuardClient:
    """Thin JSON client for the IaaS / DBaaS mock API."""

    def __init__(
        self,
        base_url: str,
        scenario: str = "ok",
        timeout: float = 10.0,
        session: requests.Session | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.scenario = scenario
        self.timeout = timeout
        self.session = session or requests.Session()

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "X-Mock-Scenario": self.scenario,
        }

    def request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        url = f"{self.base_url}{path}"
        response = self.session.request(
            method,
            url,
            headers=self._headers(),
            timeout=self.timeout,
            **kwargs,
        )
        return response

    def json(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        response = self.request(method, path, **kwargs)
        if response.status_code == 429:
            raise QuotaError("dbaas quota exceeded")
        if response.status_code >= 400:
            raise GuardError(f"{method} {path} failed: HTTP {response.status_code}")
        payload = response.json()
        if not isinstance(payload, dict):
            raise GuardError("expected a JSON object")
        return payload

    def _object(self, payload: dict[str, Any], key: str) -> dict[str, Any]:
        value = payload.get(key)
        if not isinstance(value, dict):
            raise GuardError(f"expected object field {key}")
        return value

    def create_dbaas(self, body: dict[str, Any]) -> dict[str, Any]:
        return self._object(self.json("POST", "/api/dbaas/instances", json=body), "instance")

    def metadata(self, instance_id: str) -> dict[str, Any]:
        return self._object(self.json("GET", f"/api/dbaas/instances/{instance_id}/metadata"), "instance")

    def get_dbaas(self, instance_id: str) -> dict[str, Any]:
        return self._object(self.json("GET", f"/api/dbaas/instances/{instance_id}"), "instance")

    def delete_dbaas(self, instance_id: str) -> None:
        response = self.request("DELETE", f"/api/dbaas/instances/{instance_id}")
        if response.status_code not in {200, 404}:
            raise GuardError(f"cleanup failed: HTTP {response.status_code}")

    def list_vms(self) -> list[dict[str, Any]]:
        payload = self.json("GET", "/api/iaas/instances")
        servers = payload.get("servers", [])
        if not isinstance(servers, list):
            raise GuardError("invalid iaas list")
        typed: list[dict[str, Any]] = []
        for item in servers:
            if isinstance(item, dict):
                typed.append(item)
        return typed

    def validate_goss(self, instance_id: str) -> dict[str, Any]:
        return self.json("POST", "/api/goss/validate", json={"instanceId": instance_id})

    def validate_tempest(self) -> dict[str, Any]:
        return self.json("POST", "/api/tempest/validate", json={})

    def health(self) -> dict[str, Any]:
        return self.json("GET", "/health")

    def safe_log_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        redacted = redact(payload)
        if not isinstance(redacted, dict):
            raise GuardError("redact returned a non-object")
        return redacted
