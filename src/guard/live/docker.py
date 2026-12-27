"""Docker live stand-in: sshd VM + PostgreSQL/MySQL DBaaS + real goss."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from guard.exceptions import GossError, GuardError, LiveUnavailable
from guard.goss_result import parse_goss_output
from guard.lifecycle import _set_lanes
from guard.mock_tempest import CONF_REL, SPEC_REL
from guard.models import RunRequest, RunResult, Step
from guard.ssh import connect, run_command
from guard.tempest_live import SKIP_TEMPEST_NOTE, tempest_preflight

ROOT = Path(__file__).resolve().parents[3]
COMPOSE_FILE = ROOT / "live" / "docker-compose.yml"
SPEC_DIR = ROOT / "specs" / "goss"


def docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        probe = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            check=False,
            timeout=8,
        )
    except (subprocess.TimeoutExpired, OSError):
        return False
    return probe.returncode == 0


def _run(
    args: list[str], cwd: Path | None = None, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args, cwd=cwd, env=env, capture_output=True, text=True, check=False
    )


def _compose(args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    cmd = ["docker", "compose", "-f", str(COMPOSE_FILE), *args]
    return _run(cmd, cwd=COMPOSE_FILE.parent, env=env)


def _generate_keypair(directory: Path) -> Path:
    key_path = directory / "id_ed25519"
    generated = _run(
        [
            "ssh-keygen",
            "-t",
            "ed25519",
            "-N",
            "",
            "-f",
            str(key_path),
            "-q",
        ]
    )
    if generated.returncode != 0 or not key_path.exists():
        raise LiveUnavailable(f"ssh-keygen failed: {generated.stderr}")
    return key_path


def _docker_host_key(env: dict[str, str]) -> str:
    result = _compose(
        ["exec", "-T", "vm", "cat", "/etc/ssh/ssh_host_ed25519_key.pub"], env
    )
    key = result.stdout.strip()
    if result.returncode != 0 or not key:
        raise GuardError("could not read the Docker VM SSH host key")
    return key


def _wait_ssh(
    host: str,
    port: int,
    user: str,
    key_path: Path,
    timeout_s: float,
    env: dict[str, str],
) -> str:
    deadline = time.monotonic() + timeout_s
    last_error = "not attempted"
    while time.monotonic() < deadline:
        try:
            host_key = _docker_host_key(env)
            client = connect(
                host, port, user, key_path, timeout=5, trusted_host_key=host_key
            )
            client.close()
            return host_key
        except GuardError as exc:
            last_error = str(exc)
            time.sleep(1)
    raise LiveUnavailable(f"sshd stand-in did not become ready: {last_error}")


def run_docker_cycle(
    request: RunRequest, engine_id: str, alias: str, network: str
) -> RunResult:
    result = RunResult(
        ok=False,
        mode="live",
        scenario="ok",
        engine=engine_id,
        engine_alias=alias,
        region=request.region,
        flavor=request.flavor,
        network_type=network,
        public_ip="127.0.0.1",
        private_ip="172.18.0.10",
        tempest_spec=SPEC_REL,
        tempest_conf=CONF_REL,
        tempest_mode="skipped",
        tempest_simulated=False,
        tempest_note=SKIP_TEMPEST_NOTE,
    )
    if request.target != "docker":
        result.error = "only --target docker is implemented in this release"
        _set_lanes(result)
        return result
    if not docker_available():
        result.error = "Docker daemon is not available"
        result.steps.append(Step(name="docker", status="fail", detail=result.error))
        _set_lanes(result)
        return result
    if not COMPOSE_FILE.exists():
        result.error = f"missing compose file {COMPOSE_FILE}"
        _set_lanes(result)
        return result

    runtime = Path(tempfile.mkdtemp(prefix="guard-live-"))
    env = os.environ.copy()
    env["GUARD_RUNTIME_DIR"] = str(runtime)
    env["COMPOSE_PROJECT_NAME"] = f"guardlive{os.getpid()}"
    family = "postgresql" if engine_id.startswith("postgres") else "mysql"
    spec_name = "postgres.yaml" if family == "postgresql" else "mysql.yaml"
    started = time.perf_counter()
    preflight = tempest_preflight()
    result.steps.append(
        Step(
            name="tempest-api",
            status="skip",
            detail="Docker live is not an OpenStack control plane",
            expected="Tempest API checks pass",
            actual="skipped: live Tempest not executed",
            elapsed_ms=int((time.perf_counter() - started) * 1000),
        )
    )
    result.tempest_note = str(preflight.get("note") or SKIP_TEMPEST_NOTE)
    try:
        key_path = _generate_keypair(runtime)
        pub = (runtime / "id_ed25519.pub").read_text(encoding="utf-8").strip()
        env["GUARD_SSH_PUBLIC_KEY"] = pub
        up = _compose(["up", "-d", "--build", "--wait"], env)
        result.steps.append(
            Step(
                name="compose-up",
                status="ok" if up.returncode == 0 else "fail",
                detail=(up.stdout + up.stderr)[-500:],
                elapsed_ms=int((time.perf_counter() - started) * 1000),
            )
        )
        if up.returncode != 0:
            # Older compose may not support --wait
            up = _compose(["up", "-d", "--build"], env)
            if up.returncode != 0:
                raise LiveUnavailable(up.stderr or up.stdout)
            time.sleep(8)

        result.dbaas_status = "STABLE"
        result.dbaas_id = f"docker-{engine_id}"
        result.dbaas_name = f"standin-{engine_id}"
        result.vm_id = "docker-vm"
        result.goss_spec = f"specs/goss/{spec_name}"
        result.goss_mode = "live"
        result.family = family
        result.steps.append(
            Step(name="wait-stable", status="ok", detail="compose services healthy")
        )

        user = os.environ.get("GUARD_SSH_USER", "guard")
        port = int(os.environ.get("GUARD_SSH_PORT", "2222"))
        host_key = _wait_ssh(
            "127.0.0.1",
            port,
            user,
            key_path,
            timeout_s=max(request.timeout_s, 60),
            env=env,
        )
        result.steps.append(
            Step(name="ssh", status="ok", detail=f"guard@127.0.0.1:{port}")
        )

        client = connect(
            "127.0.0.1", port, user, key_path, timeout=20, trusted_host_key=host_key
        )
        temp_dir = ""
        try:
            spec_src = SPEC_DIR / spec_name
            spec_text = spec_src.read_text(encoding="utf-8")
            code, created, err = run_command(client, "umask 077; mktemp -d", timeout=20)
            created = created.strip()
            if (
                code != 0
                or not re.fullmatch(r"/[A-Za-z0-9._/-]+", created)
                or created == "/"
            ):
                raise GuardError(
                    err or "could not create a private remote temporary directory"
                )
            temp_dir = created
            remote_spec = f"{temp_dir}/goss.yaml"
            # Write spec on the VM via stdin to avoid scp dependency on Windows.
            code, _out, err = run_command(
                client,
                f"umask 077; cat > {remote_spec}",
                timeout=20,
                stdin_text=spec_text,
            )
            if code != 0:
                raise GuardError(f"failed to copy goss spec: {err}")
            code, out, err = run_command(
                client,
                f"set -a; [ -f /etc/environment ] && . /etc/environment; set +a; goss -g {remote_spec} validate -f documentation",
                timeout=60,
            )
            combined = (out + "\n" + err).strip()
            summary = parse_goss_output(combined)
            result.goss_failed = summary.failed
            result.goss_output = summary.raw
            result.goss_spec = f"specs/goss/{spec_name}"
            result.goss_mode = "live"
            result.goss_simulated = False
            result.goss_checks = [
                {
                    "id": item.id,
                    "title": item.title,
                    "spec": result.goss_spec,
                    "expected": item.expected,
                    "actual": item.actual,
                    "status": item.status,
                    "kind": "harness"
                    if item.id in {"tcp:2222", "sshd"}
                    else "dependency",
                }
                for item in summary.checks
            ]
            if summary.failed or code != 0:
                failed = ", ".join(summary.failed_ids)
                raise GossError(
                    f"goss Failed: {summary.failed}"
                    + (f" ({failed})" if failed else "")
                )
            result.steps.append(
                Step(name="goss-validate", status="ok", detail="Failed: 0")
            )
            result.ok = True
        finally:
            try:
                if temp_dir:
                    code, _out, err = run_command(
                        client, f"rm -rf -- {temp_dir}", timeout=20
                    )
                    if code != 0:
                        raise GuardError(err or "failed to remove temp files")
            finally:
                client.close()
        return result
    except Exception as exc:  # noqa: BLE001
        result.error = str(exc)
        result.steps.append(Step(name="error", status="fail", detail=str(exc)))
        return result
    finally:
        down = _compose(["down", "-v", "--remove-orphans"], env)
        result.cleaned_up = down.returncode == 0
        result.steps.append(
            Step(
                name="cleanup",
                status="ok" if result.cleaned_up else "fail",
                detail=(down.stdout + down.stderr)[-300:],
            )
        )
        shutil.rmtree(runtime, ignore_errors=True)
        _set_lanes(result)
