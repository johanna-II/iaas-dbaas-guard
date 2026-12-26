from pathlib import Path

import pytest

from guard.live.docker import COMPOSE_FILE, SPEC_DIR, docker_available


@pytest.mark.unit
def test_compose_file_exists() -> None:
    assert COMPOSE_FILE.exists()
    text = COMPOSE_FILE.read_text(encoding="utf-8")
    assert "postgres:" in text
    assert "mysql:" in text
    assert "vm:" in text


@pytest.mark.unit
def test_goss_specs_exist() -> None:
    postgres = (SPEC_DIR / "postgres.yaml").read_text(encoding="utf-8")
    mysql = (SPEC_DIR / "mysql.yaml").read_text(encoding="utf-8")
    assert "tcp:2222:" in postgres
    assert "tcp:2222:" in mysql
    assert "tcp:22:" not in postgres
    assert "tcp:22:" not in mysql


@pytest.mark.unit
def test_docker_available_is_bool() -> None:
    assert docker_available() in {True, False}


@pytest.mark.unit
def test_live_docker_without_daemon_fails_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    from guard.live import docker as docker_mod
    from guard.models import RunRequest

    monkeypatch.setattr(docker_mod, "docker_available", lambda: False)
    result = docker_mod.run_docker_cycle(
        RunRequest(mode="live", target="docker"),
        "postgres-public",
        "5633",
        "PUBLIC",
    )
    assert not result.ok
    assert "Docker" in (result.error or "")


@pytest.mark.unit
def test_spec_dir_is_absolute() -> None:
    assert SPEC_DIR.is_absolute()
    assert Path(SPEC_DIR).name == "goss"
