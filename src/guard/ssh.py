"""SSH helpers for live stand-in and GCP guest checks."""

from __future__ import annotations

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
) -> paramiko.SSHClient:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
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
