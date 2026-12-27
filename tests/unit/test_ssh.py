from pathlib import Path

import paramiko
import pytest

from guard.exceptions import GuardError
from guard.ssh import connect


@pytest.mark.unit
def test_ssh_rejects_unknown_hosts_and_loads_known_hosts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    key = paramiko.ECDSAKey.generate()
    known = tmp_path / "known_hosts"
    known.write_text(
        f"203.0.113.10 {key.get_name()} {key.get_base64()}\n", encoding="utf-8"
    )
    monkeypatch.setenv("GUARD_SSH_KNOWN_HOSTS", str(known))
    observed: list[paramiko.SSHClient] = []

    def fake_connect(self: paramiko.SSHClient, **_kwargs: object) -> None:
        observed.append(self)

    monkeypatch.setattr(paramiko.SSHClient, "connect", fake_connect)
    connect("203.0.113.10", 22, "sample-user", tmp_path / "id")
    client = observed[0]
    assert isinstance(client._policy, paramiko.RejectPolicy)  # type: ignore[attr-defined]
    assert client._system_host_keys.lookup("203.0.113.10")["ecdsa-sha2-nistp256"] == key  # type: ignore[attr-defined]


@pytest.mark.unit
def test_ssh_pins_docker_host_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    key = paramiko.ECDSAKey.generate()

    def fake_connect(self: paramiko.SSHClient, **_kwargs: object) -> None:
        assert isinstance(self._policy, paramiko.RejectPolicy)  # type: ignore[attr-defined]
        stored = self.get_host_keys().lookup("[127.0.0.1]:2222")
        assert stored is not None
        assert stored[key.get_name()] == key

    monkeypatch.setattr(paramiko.SSHClient, "connect", fake_connect)
    connect(
        "127.0.0.1",
        2222,
        "guard",
        tmp_path / "id",
        trusted_host_key=f"{key.get_name()} {key.get_base64()}",
    )
    with pytest.raises(GuardError, match="invalid SSH host key"):
        connect("127.0.0.1", 2222, "guard", tmp_path / "id", trusted_host_key="invalid")
