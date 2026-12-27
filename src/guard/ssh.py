"""SSH helpers for live stand-in and GCP guest checks."""

from __future__ import annotations

import os
from pathlib import Path

import paramiko

from guard.exceptions import GuardError
from guard.goss_result import strip_ansi


def connect(
    host: str,
    port: int,
    username: str,
    key_path: Path,
    timeout: float = 20.0,
    *,
    trusted_host_key: str | None = None,
) -> paramiko.SSHClient:
    client = paramiko.SSHClient()
    try:
        client.set_missing_host_key_policy(paramiko.RejectPolicy())
        if trusted_host_key is not None:
            parts = trusted_host_key.split()
            if len(parts) < 2:
                raise GuardError("invalid SSH host key")
            name = host if port == 22 else f"[{host}]:{port}"
            entry = paramiko.hostkeys.HostKeyEntry.from_line(
                f"{name} {parts[0]} {parts[1]}"
            )
            if entry is None or entry.key is None:
                raise GuardError("invalid SSH host key")
            client.get_host_keys().add(name, entry.key.get_name(), entry.key)
        else:
            custom = os.environ.get("GUARD_SSH_KNOWN_HOSTS", "").strip()
            if custom:
                client.load_system_host_keys(str(Path(custom).expanduser()))
            else:
                client.load_system_host_keys()
                google_hosts = Path.home() / ".ssh" / "google_compute_known_hosts"
                if google_hosts.is_file():
                    client.load_system_host_keys(str(google_hosts))
        client.connect(
            hostname=host,
            port=port,
            username=username,
            key_filename=str(key_path),
            timeout=timeout,
            banner_timeout=timeout,
            auth_timeout=timeout,
            allow_agent=False,
            look_for_keys=False,
        )
    except Exception as exc:  # noqa: BLE001
        client.close()
        if "not found in known_hosts" in str(exc):
            raise GuardError(
                "ssh connect failed: unknown SSH host key. Verify the server fingerprint "
                "and add it to ~/.ssh/known_hosts or GUARD_SSH_KNOWN_HOSTS."
            ) from exc
        raise GuardError(f"ssh connect failed: {exc}") from exc
    return client


def run_command(
    client: paramiko.SSHClient,
    command: str,
    timeout: float = 60.0,
    stdin_text: str | None = None,
) -> tuple[int, str, str]:
    stdin, stdout, stderr = client.exec_command(command, timeout=timeout)
    if stdin_text is not None:
        stdin.write(stdin_text)
        stdin.channel.shutdown_write()
    out = strip_ansi(stdout.read().decode("utf-8", errors="replace"))
    err = strip_ansi(stderr.read().decode("utf-8", errors="replace"))
    code = stdout.channel.recv_exit_status()
    return code, out, err
