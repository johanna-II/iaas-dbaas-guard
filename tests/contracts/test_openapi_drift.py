"""OpenAPI drift checks against Flask mock routes and the Worker."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "docs" / "openapi" / "guard-api.yaml"
PUBLIC_SPEC = ROOT / "web" / "public" / "openapi.yaml"
WORKER = ROOT / "workers" / "guard-api" / "src" / "index.ts"
FLASK = ROOT / "src" / "mock_server" / "app.py"

SPEC_PATH = re.compile(r"^  (/[^:\s]*):\s*$")
SPEC_METHOD = re.compile(r"^    (get|post|put|patch|delete):\s*$")
WORKER_ROUTE = re.compile(r"""app\.(get|post|put|patch|delete)\(\s*['"]([^'"]+)['"]""")
FLASK_ROUTE = re.compile(
    r"""@app\.(get|post|put|patch|delete)\(\s*['"]([^'"]+)['"]"""
)


def spec_operations(path: Path = SPEC) -> set[tuple[str, str]]:
    ops: set[tuple[str, str]] = set()
    current: str | None = None
    in_paths = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("paths:"):
            in_paths = True
            continue
        if in_paths and line and not line.startswith(" "):
            break
        if not in_paths:
            continue
        if match := SPEC_PATH.match(line):
            current = match.group(1)
        elif current and (match := SPEC_METHOD.match(line)):
            ops.add((match.group(1).upper(), current))
    return ops


def worker_operations() -> set[tuple[str, str]]:
    source = WORKER.read_text(encoding="utf-8")
    ops = set()
    for method, path in WORKER_ROUTE.findall(source):
        ops.add((method.upper(), re.sub(r":(\w+)", r"{\1}", path)))
    return ops


def flask_operations() -> set[tuple[str, str]]:
    source = FLASK.read_text(encoding="utf-8")
    ops = set()
    for method, path in FLASK_ROUTE.findall(source):
        converted = re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", path)
        converted = (
            converted.replace("{instance_id}", "{instanceId}")
            .replace("{vm_id}", "{vmId}")
            .replace("{run_id}", "{runId}")
        )
        ops.add((method.upper(), converted))
    return ops


@pytest.mark.contract
def test_spec_has_operations() -> None:
    assert spec_operations()


@pytest.mark.contract
def test_public_spec_matches_docs() -> None:
    assert PUBLIC_SPEC.read_text(encoding="utf-8") == SPEC.read_text(encoding="utf-8")


@pytest.mark.contract
def test_spec_is_valid_yaml() -> None:
    yaml = pytest.importorskip("yaml")
    document = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    assert str(document.get("openapi", "")).startswith("3.")
    parsed = {(method.upper(), path) for path, ops in document["paths"].items() for method in ops}
    assert parsed == spec_operations()


@pytest.mark.contract
def test_every_documented_operation_exists_in_flask() -> None:
    missing = spec_operations() - flask_operations()
    assert not missing, f"in spec but not in Flask: {sorted(missing)}"


@pytest.mark.contract
def test_public_flask_routes_are_documented() -> None:
    public = {
        (method, path)
        for method, path in flask_operations()
        if path in {"/health", "/openapi.yaml"} or path.startswith("/api/")
    }
    undocumented = public - spec_operations()
    # /api/reset is a test helper and is intentionally undocumented.
    undocumented.discard(("POST", "/api/reset"))
    undocumented.discard(("GET", "/api/openapi.yaml"))
    assert not undocumented, f"Flask routes missing from spec: {sorted(undocumented)}"


@pytest.mark.contract
def test_every_documented_operation_exists_in_worker() -> None:
    if not WORKER.exists():
        pytest.skip("worker source not present")
    missing = spec_operations() - worker_operations()
    assert not missing, f"in spec but not in Worker: {sorted(missing)}"


@pytest.mark.contract
def test_public_worker_routes_are_documented() -> None:
    if not WORKER.exists():
        pytest.skip("worker source not present")
    public = {(m, p) for m, p in worker_operations() if p == "/health" or p.startswith("/api/") or p == "/openapi.yaml"}
    undocumented = public - spec_operations()
    assert not undocumented, f"Worker routes missing from spec: {sorted(undocumented)}"


@pytest.mark.contract
def test_spec_mentions_goss_and_dbaas_separately() -> None:
    text = SPEC.read_text(encoding="utf-8")
    assert "goss" in text
    assert "dbaas" in text.lower() or "DBaaS" in text
    assert "tempest" in text.lower() or "Tempest" in text
