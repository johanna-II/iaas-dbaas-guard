from __future__ import annotations

import pytest

from mock_server.app import create_app
from mock_server.store import Store


@pytest.fixture
def store() -> Store:
    return Store()


@pytest.fixture
def client(store: Store):
    app = create_app(store)
    app.config["TESTING"] = True
    return app.test_client()
