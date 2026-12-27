import os

import pytest

from guard.lifecycle import run_cycle
from guard.models import RunRequest


def _gcp_ready() -> bool:
    return bool(os.environ.get("GUARD_GCP_HOST") and os.environ.get("GUARD_GCP_USER"))


@pytest.mark.live
@pytest.mark.skipif(
    not _gcp_ready(), reason="GUARD_GCP_HOST and GUARD_GCP_USER are required"
)
@pytest.mark.timeout(300)
def test_gcp_live_postgres_cycle() -> None:
    result = run_cycle(
        RunRequest(mode="live", target="gcp", engine="postgres-public", timeout_s=180)
    )
    assert result.cleaned_up
    assert result.ok, result.error
    assert result.goss_failed == 0
    assert result.goss_spec == "specs/goss/gcp-postgres.yaml"
    resources = {
        str(item.get("id", "")).split(":", 1)[0] for item in result.goss_checks
    }
    assert {"Addr", "Command", "File", "Package", "Service", "User"} <= resources
    assert any(step.name == "goss-cli" and step.status == "ok" for step in result.steps)
