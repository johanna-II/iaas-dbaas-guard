import pytest

from guard.lifecycle import run_cycle
from guard.live.docker import docker_available
from guard.models import RunRequest


@pytest.mark.live
@pytest.mark.skipif(not docker_available(), reason="Docker daemon is not available")
@pytest.mark.timeout(300)
def test_docker_live_postgres_cycle() -> None:
    result = run_cycle(
        RunRequest(mode="live", target="docker", engine="postgres-public", timeout_s=120)
    )
    assert result.cleaned_up
    assert result.ok, result.error
    assert result.goss_failed == 0
