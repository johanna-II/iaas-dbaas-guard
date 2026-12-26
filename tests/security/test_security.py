from __future__ import annotations

import os
from pathlib import Path

import pytest

from guard.client import GuardClient
from guard.redact import redact
from mock_server.app import create_app
from mock_server.store import Store

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {".git", ".venv", "node_modules", ".next", "out", "__pycache__", ".mypy_cache", ".ruff_cache"}


def _iter_files() -> list[Path]:
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [name for name in dirnames if name not in SKIP_DIRS]
        for name in filenames:
            files.append(Path(dirpath) / name)
    return files


@pytest.mark.security
def test_no_pem_files() -> None:
    pems = [path for path in _iter_files() if path.suffix == ".pem"]
    assert pems == []


@pytest.mark.security
def test_no_private_key_blocks() -> None:
    offenders = []
    for path in _iter_files():
        if path.suffix.lower() not in {".py", ".md", ".yml", ".yaml", ".json", ".ts", ".tsx", ".env", ".txt", ".sh"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if path.name == "test_security.py":
            continue
        marker = "BEGIN " + "RSA PRIVATE KEY"
        alt = "BEGIN " + "OPENSSH PRIVATE KEY"
        if marker in text or alt in text:
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []


@pytest.mark.security
def test_no_placeholder_github_token() -> None:
    needle = "1" * 40
    for path in _iter_files():
        if path.name == "test_security.py":
            continue
        if path.suffix.lower() not in {".py", ".md", ".yml", ".yaml", ".json", ".ts", ".sh"}:
            continue
        assert needle not in path.read_text(encoding="utf-8", errors="ignore")


@pytest.mark.security
def test_no_hardcoded_admin_password() -> None:
    for path in (ROOT / "src").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert '"password": "admin"' not in text  # pragma: allowlist secret
        assert '"password": "goss-admin"' not in text  # pragma: allowlist secret


@pytest.mark.security
def test_sql_injection_engine_rejected() -> None:
    client = create_app(Store()).test_client()
    for payload in ["'; DROP TABLE instances; --", "1 OR 1=1", "postgres-public'; --"]:
        response = client.post("/api/dbaas/instances", json={"engine": payload})
        assert response.status_code == 400


@pytest.mark.security
def test_path_traversal_instance_id(client=None) -> None:
    api = create_app(Store()).test_client()
    response = api.get("/api/dbaas/instances/../../etc/passwd")
    assert response.status_code in {404, 400}


@pytest.mark.security
def test_redact_keeps_logs_clean() -> None:
    payload = {"password": "nope", "token": "abcd", "engine": "mysql-public"}  # pragma: allowlist secret
    cleaned = redact(payload)
    assert cleaned["password"] == "[redacted]"
    assert "nope" not in str(cleaned)


@pytest.mark.security
def test_client_redacts() -> None:
    client = GuardClient("http://127.0.0.1:9")
    cleaned = client.safe_log_payload({"authorization": "secret", "region": "kr"})
    assert cleaned["authorization"] == "[redacted]"


@pytest.mark.security
def test_no_oci_credentials_in_tree() -> None:
    marker = "BEGIN " + "RSA PRIVATE KEY"
    for path in _iter_files():
        if path.name in {"test_security.py", "test_redact.py"}:
            continue
        if path.suffix.lower() not in {".py", ".yml", ".yaml", ".md", ".env", ".json"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert marker not in text


@pytest.mark.security
def test_compose_does_not_embed_real_secrets() -> None:
    text = (ROOT / "live" / "docker-compose.yml").read_text(encoding="utf-8")
    assert "standin-local-only" in text
    assert "BEGIN " not in text
