"""HTTP client against a live Flask server."""

from __future__ import annotations

import threading
from collections.abc import Iterator

import pytest
from werkzeug.serving import make_server

from guard.client import GuardClient
from guard.lifecycle import run_cycle
from guard.models import RunRequest
from mock_server.app import create_app
from mock_server.store import Store


@pytest.fixture
def live_url() -> Iterator[str]:
    store = Store()
    app = create_app(store)
    server = make_server("127.0.0.1", 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    try:
        yield f"http://{host}:{port}"
    finally:
        server.shutdown()
        thread.join(timeout=5)


@pytest.mark.integration
def test_http_health(live_url: str) -> None:
    client = GuardClient(live_url)
    assert client.health()["status"] == "ok"


@pytest.mark.integration
def test_http_cycle(live_url: str) -> None:
    result = run_cycle(
        RunRequest(engine="mysql-public", timeout_s=5, poll_interval_s=0.01),
        base_url=live_url,
    )
    assert result.ok, result.error
    assert result.cleaned_up


@pytest.mark.integration
def test_http_quota(live_url: str) -> None:
    result = run_cycle(
        RunRequest(scenario="quota", timeout_s=5, poll_interval_s=0.01),
        base_url=live_url,
    )
    assert not result.ok
    assert "quota" in (result.error or "")
