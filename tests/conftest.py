"""Shared pytest options. `--mode mock` is the default; `--use-mock` is an alias."""

from __future__ import annotations

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--mode", action="store", default="mock", choices=("mock", "live"))
    parser.addoption("--target", action="store", default=None)
    parser.addoption("--use-mock", action="store_true", default=False)


@pytest.fixture
def mode(request: pytest.FixtureRequest) -> str:
    if request.config.getoption("--use-mock"):
        return "mock"
    return str(request.config.getoption("--mode"))
