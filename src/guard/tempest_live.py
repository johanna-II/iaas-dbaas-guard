"""Detect a live Tempest environment without creating cloud resources."""

from __future__ import annotations

import os
import shutil
from typing import Any

from guard.mock_tempest import CONF_REL, MOCK_TEMPEST_NOTE, SPEC_REL

LIVE_TEMPEST_NOTE = (
    "Live Tempest requires a reachable OpenStack cloud, a tempest binary, "
    "and OS_* credentials in the operator environment. This harness does "
    "not create an account or cloud resources. Docker live is a goss "
    "stand-in, not an OpenStack control plane. GCP live is an existing "
    "IaaS guest sample."
)

SKIP_TEMPEST_NOTE = (
    "Tempest lane skipped. Full Tempest was not executed. "
    + LIVE_TEMPEST_NOTE
)


def tempest_binary() -> str | None:
    """Return the tempest executable path when it is on PATH."""
    return shutil.which("tempest")


def openstack_env_ready() -> bool:
    """True when the minimum OpenStack auth variables are present."""
    required = ("OS_AUTH_URL", "OS_USERNAME", "OS_PROJECT_NAME")
    return all(os.environ.get(name) for name in required)


def live_tempest_ready() -> bool:
    """True when a live Tempest run could be attempted."""
    return tempest_binary() is not None and openstack_env_ready()


def tempest_preflight() -> dict[str, Any]:
    """Report Tempest readiness. Never creates resources."""
    binary = tempest_binary()
    env_ready = openstack_env_ready()
    ready = binary is not None and env_ready
    return {
        "ready": ready,
        "tempest_binary": binary,
        "os_auth_url_set": bool(os.environ.get("OS_AUTH_URL")),
        "os_username_set": bool(os.environ.get("OS_USERNAME")),
        "os_project_name_set": bool(os.environ.get("OS_PROJECT_NAME")),
        "spec": SPEC_REL,
        "conf": CONF_REL,
        "cloud": False,
        "creates_resources": False,
        "note": LIVE_TEMPEST_NOTE if not ready else (
            "Tempest binary and OS_* variables are present. This preflight "
            "does not start tempest and does not create resources. Run the "
            "documented live path only against a cloud you already operate."
        ),
        "mock_note": MOCK_TEMPEST_NOTE,
    }
