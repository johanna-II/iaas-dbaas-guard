"""GCP IaaS live sample: existing VM, localhost PostgreSQL, real goss over SSH."""

from __future__ import annotations

import os
import re
import secrets
import time
from dataclasses import dataclass
from pathlib import Path

from guard.exceptions import GossError, GuardError, LiveUnavailable
from guard.goss_result import parse_goss_output
from guard.lifecycle import _set_lanes
from guard.mock_tempest import CONF_REL, SPEC_REL
from guard.models import RunRequest, RunResult, Step
from guard.ssh import connect, run_command
from guard.tempest_live import tempest_preflight

ROOT = Path(__file__).resolve().parents[3]
BOOTSTRAP = ROOT / "live" / "gcp" / "bootstrap.sh"
SPEC_PATH = ROOT / "specs" / "goss" / "gcp-postgres.yaml"
INCLUDE_PATH = ROOT / "specs" / "goss" / "gcp-include.yaml"
SPEC_REL_GCP = "specs/goss/gcp-postgres.yaml"
ENV_NAME = ".guard-live.env"
INCLUDE_PLACEHOLDER = "__GUARD_INCLUDE__"


@dataclass(frozen=True)
class _RemotePaths:
    directory: str

    @property
    def spec(self) -> str:
        return f"{self.directory}/goss.yaml"

    @property
    def include(self) -> str:
        return f"{self.directory}/goss-include.yaml"

    @property
    def bootstrap(self) -> str:
        return f"{self.directory}/bootstrap.sh"

    @property
    def add(self) -> str:
        return f"{self.directory}/goss-add.yaml"

    @property
    def auto(self) -> str:
        return f"{self.directory}/goss-auto.yaml"

    @property
    def serve_pid(self) -> str:
        return f"{self.directory}/goss-serve.pid"

    @property
    def serve_log(self) -> str:
        return f"{self.directory}/goss-serve.log"


SERVE_ADDR = "127.0.0.1:18080"

GCP_LIVE_NOTE = (
    "GCP live uses an existing IaaS VM. PostgreSQL on localhost is a "
    "self-hosted stand-in for the DBaaS dependency. Real goss runs over SSH "
    "and covers every goss resource type plus validate/add/autoadd/render/serve. "
    "goss serve binds to localhost only. Tempest is skipped because GCP is not "
    "OpenStack. Cleanup leaves the VM running. "
    "Guest baseline checks cover OS release, package consistency, failed services, and NTP synchronization."
)

SKIP_TEMPEST_GCP = (
    "Tempest lane skipped. GCP live is an IaaS guest sample, not an OpenStack "
    "control plane. Full Tempest was not executed."
)

PASSWORD_OK = re.compile(r"^[A-Za-z0-9._~-]+$")
USER_OK = re.compile(r"^[A-Za-z_][A-Za-z0-9._-]*$")
HOME_OK = re.compile(r"^/[A-Za-z0-9._/-]+$")
DEPENDENCY_CHECKS = {
    ("Command", "postgres-ready"),
    ("Command", "postgres-select"),
    ("Port", "tcp:5432"),
    ("Process", "postgres"),
    ("Package", "postgresql"),
    ("Package", "postgresql-client"),
    ("Service", "postgresql"),
    ("Addr", "tcp://127.0.0.1:5432"),
    ("File", "/etc/postgresql"),
    ("File", "/usr/bin/psql"),
}


def _goss_cli(paths: _RemotePaths) -> str:
    return f"""
    set -euo pipefail
    stop_serve() {{
      if [[ -f {paths.serve_pid} ]]; then
        kill "$(cat {paths.serve_pid})" >/dev/null 2>&1 || true
        rm -f {paths.serve_pid}
      fi
    }}
    trap stop_serve EXIT
    render_out="$(goss -g {paths.spec} render)"
    printf '%s\\n' "$render_out" | grep -q 'postgresql:'
    printf '%s\\n' "$render_out" | grep -q '/usr/bin/psql:'
    rm -f {paths.add} {paths.auto}
    goss -g {paths.add} add package curl >/dev/null
    goss -g {paths.add} validate -f silent
    goss -g {paths.auto} autoadd user postgres >/dev/null
    goss -g {paths.auto} validate -f silent
    set -a
    . "$HOME/{ENV_NAME}"
    set +a
    nohup goss -g {paths.spec} serve -l {SERVE_ADDR} >{paths.serve_log} 2>&1 &
    echo $! > {paths.serve_pid}
    for _ in $(seq 1 20); do
      if ss -lnt | grep -q '{SERVE_ADDR}'; then
        break
      fi
      sleep 0.2
    done
    ss -lnt | grep -q '{SERVE_ADDR}'
    if ss -lnt | grep -E '0\\.0\\.0\\.0:18080|\\[::\\]:18080|\\*:18080' >/dev/null; then
      echo "goss serve bound beyond localhost" >&2
      exit 1
    fi
    code="$(curl -sS -o /dev/null -w '%{{http_code}}' http://{SERVE_ADDR}/healthz)"
    if [[ "$code" != "200" ]]; then
      echo "goss serve healthz returned $code" >&2
      exit 1
    fi
    stop_serve
    sleep 0.2
    if ss -lnt | grep -q ':18080'; then
      echo "goss serve stayed up after stop" >&2
      exit 1
    fi
    echo goss-cli-ok
    """.strip()


BASELINE_CHECKS = {
    "image-os-release",
    "image-packages",
    "image-services",
    "ntp-enabled",
    "ntp-synchronized",
}


def _check_kind(resource: str, resource_id: str) -> str:
    if (resource, resource_id) in DEPENDENCY_CHECKS:
        return "dependency"
    if resource == "Command" and resource_id in BASELINE_CHECKS:
        return "baseline"
    return "harness"


def gcp_settings() -> dict[str, str | int]:
    """Read GCP live SSH settings from the environment."""
    host = os.environ.get("GUARD_GCP_HOST", "").strip()
    user = os.environ.get("GUARD_GCP_USER", "").strip()
    key = os.environ.get("GUARD_GCP_KEY", "").strip()
    port_raw = os.environ.get("GUARD_GCP_PORT", "22").strip() or "22"
    try:
        port = int(port_raw)
    except ValueError as exc:
        raise LiveUnavailable(f"GUARD_GCP_PORT must be an integer: {port_raw}") from exc
    default_key = Path.home() / ".ssh" / "google_compute_engine"
    key_path = Path(key) if key else default_key
    return {"host": host, "user": user, "key": str(key_path), "port": port}


def _fail(result: RunResult, error: str, step: str = "error") -> RunResult:
    result.error = error
    result.steps.append(Step(name=step, status="fail", detail=error))
    result.cleaned_up = True
    result.steps.append(Step(name="cleanup", status="skip", detail="nothing to clean"))
    _set_lanes(result)
    return result


def _password_from_env_file(text: str) -> str | None:
    for line in text.splitlines():
        if line.startswith("DBAAS_PASSWORD="):
            value = line.split("=", 1)[1].strip()
            return value or None
    return None


def _assert_password(password: str) -> None:
    if not PASSWORD_OK.fullmatch(password):
        raise LiveUnavailable(
            "GUARD_DB_PASSWORD must use letters, digits, and . _ ~ - only"
        )


def run_gcp_cycle(
    request: RunRequest, engine_id: str, alias: str, network: str
) -> RunResult:
    family = "postgresql" if engine_id.startswith("postgres") else "mysql"
    result = RunResult(
        ok=False,
        mode="live",
        scenario="ok",
        engine=engine_id,
        engine_alias=alias,
        region=request.region,
        flavor=request.flavor,
        network_type=network,
        family=family,
        tempest_spec=SPEC_REL,
        tempest_conf=CONF_REL,
        tempest_mode="skipped",
        tempest_simulated=False,
        tempest_note=SKIP_TEMPEST_GCP,
        goss_spec=SPEC_REL_GCP,
        goss_mode="live",
        goss_simulated=False,
        goss_note=GCP_LIVE_NOTE,
    )
    started = time.perf_counter()
    preflight = tempest_preflight()
    result.steps.append(
        Step(
            name="tempest-api",
            status="skip",
            detail="GCP live is not an OpenStack control plane",
            expected="Tempest API checks pass",
            actual="skipped: live Tempest not executed",
            elapsed_ms=int((time.perf_counter() - started) * 1000),
        )
    )
    result.tempest_note = SKIP_TEMPEST_GCP
    if preflight.get("ready"):
        result.tempest_note = (
            SKIP_TEMPEST_GCP + " Preflight found a tempest binary and OS_* variables, "
            "but this GCP sample still does not run Tempest."
        )
    if family != "postgresql":
        return _fail(
            result,
            "GCP live sample supports postgres engines only; MySQL is left on Docker live",
            "engine",
        )
    if not BOOTSTRAP.exists() or not SPEC_PATH.exists() or not INCLUDE_PATH.exists():
        return _fail(result, "missing GCP live bootstrap or goss spec")

    try:
        settings = gcp_settings()
    except LiveUnavailable as exc:
        return _fail(result, str(exc), "config")

    host = str(settings["host"])
    user = str(settings["user"])
    key_path = Path(str(settings["key"]))
    port = int(settings["port"])
    if not host:
        return _fail(result, "GUARD_GCP_HOST is required for --target gcp", "config")
    if not user:
        return _fail(result, "GUARD_GCP_USER is required for --target gcp", "config")
    if not USER_OK.fullmatch(user):
        return _fail(result, "GUARD_GCP_USER contains unsupported characters", "config")
    if not key_path.exists():
        return _fail(result, f"SSH key not found: {key_path}", "config")

    result.public_ip = host
    result.dbaas_id = "gcp-selfhosted-postgres"
    result.dbaas_name = "localhost-postgres"
    timeout_s = max(request.timeout_s, 180.0)
    client = None
    paths: _RemotePaths | None = None
    try:
        started = time.perf_counter()
        client = connect(host, port, user, key_path, timeout=20)
        code, hostname, err = run_command(client, "hostname", timeout=20)
        if code != 0:
            raise LiveUnavailable(err or "hostname failed")
        result.vm_id = hostname.strip() or host
        result.steps.append(
            Step(
                name="ssh",
                status="ok",
                detail=f"{user}@{host}:{port}",
                elapsed_ms=int((time.perf_counter() - started) * 1000),
            )
        )

        started = time.perf_counter()
        password = os.environ.get("GUARD_DB_PASSWORD", "").strip()
        if password:
            _assert_password(password)
        else:
            _code, env_text, _err = run_command(
                client,
                f'test -f "$HOME/{ENV_NAME}" && cat "$HOME/{ENV_NAME}" || true',
                timeout=20,
            )
            existing = _password_from_env_file(env_text)
            password = existing or secrets.token_urlsafe(18)
            _assert_password(password)
        put_env = f'umask 077; cat > "$HOME/{ENV_NAME}"'
        code, _out, err = run_command(
            client, put_env, timeout=20, stdin_text=f"DBAAS_PASSWORD={password}\n"
        )
        if code != 0:
            raise LiveUnavailable(f"failed to write guest env: {err}")

        code, home, err = run_command(client, 'printf %s "$HOME"', timeout=20)
        home = home.strip()
        if code != 0 or not HOME_OK.fullmatch(home):
            raise LiveUnavailable(err or "could not resolve remote HOME")
        code, temp_dir, err = run_command(client, "umask 077; mktemp -d", timeout=20)
        temp_dir = temp_dir.strip()
        if (
            code != 0
            or not re.fullmatch(r"/[A-Za-z0-9._/-]+", temp_dir)
            or temp_dir == "/"
        ):
            raise LiveUnavailable(
                err or "could not create a private remote temporary directory"
            )
        paths = _RemotePaths(temp_dir)

        script = BOOTSTRAP.read_text(encoding="utf-8").replace("\r\n", "\n")
        code, _out, err = run_command(
            client,
            f"umask 077; cat > {paths.bootstrap} && chmod 700 {paths.bootstrap}",
            timeout=20,
            stdin_text=script,
        )
        if code != 0:
            raise LiveUnavailable(f"failed to copy bootstrap: {err}")
        # sudo resets HOME; source the login user's env file by absolute path.
        boot_cmd = (
            "sudo bash -lc "
            f"'set -a; . {home}/{ENV_NAME}; set +a; bash {paths.bootstrap}'"
        )
        code, out, err = run_command(client, boot_cmd, timeout=max(timeout_s, 300.0))
        combined = (out + "\n" + err).strip()
        if code != 0 or "bootstrap-ok" not in out:
            raise LiveUnavailable(combined[-800:] or "bootstrap failed")
        result.steps.append(
            Step(
                name="bootstrap",
                status="ok",
                detail="postgresql localhost and goss ready",
                elapsed_ms=int((time.perf_counter() - started) * 1000),
            )
        )

        started = time.perf_counter()
        code, out, err = run_command(
            client, "pg_isready -h 127.0.0.1 -p 5432 -U guard -d guard", timeout=20
        )
        if code != 0:
            raise LiveUnavailable((out + err).strip() or "postgres is not ready")
        result.dbaas_status = "STABLE"
        result.private_ip = "127.0.0.1"
        result.steps.append(
            Step(
                name="wait-stable",
                status="ok",
                detail="localhost postgres accepting connections",
                elapsed_ms=int((time.perf_counter() - started) * 1000),
            )
        )
        result.match_reason = "existing GCP IaaS VM from GUARD_GCP_HOST"
        result.steps.append(
            Step(name="find-vm", status="ok", detail=result.vm_id or host)
        )

        started = time.perf_counter()
        spec_text = (
            SPEC_PATH.read_text(encoding="utf-8")
            .replace("\r\n", "\n")
            .replace(INCLUDE_PLACEHOLDER, paths.include)
        )
        include_text = INCLUDE_PATH.read_text(encoding="utf-8").replace("\r\n", "\n")
        code, _out, err = run_command(
            client,
            f"umask 077; cat > {paths.include}",
            timeout=20,
            stdin_text=include_text,
        )
        if code != 0:
            raise GuardError(f"failed to copy goss include: {err}")
        code, _out, err = run_command(
            client,
            f"umask 077; cat > {paths.spec}",
            timeout=20,
            stdin_text=spec_text,
        )
        if code != 0:
            raise GuardError(f"failed to copy goss spec: {err}")
        code, out, err = run_command(
            client,
            (
                f'set -a; . "$HOME/{ENV_NAME}"; set +a; '
                f"goss -g {paths.spec} validate -f documentation"
            ),
            timeout=60,
        )
        combined = (out + "\n" + err).strip()
        summary = parse_goss_output(combined)
        result.goss_failed = summary.failed
        result.goss_output = summary.raw
        result.goss_checks = [
            {
                "id": item.id,
                "title": item.title,
                "spec": result.goss_spec,
                "expected": item.expected,
                "actual": item.actual,
                "status": item.status,
                "kind": _check_kind(item.resource, item.resource_id or item.id),
            }
            for item in summary.checks
        ]
        if summary.failed or code != 0:
            failed = ", ".join(summary.failed_ids)
            raise GossError(
                f"goss Failed: {summary.failed}" + (f" ({failed})" if failed else "")
            )
        resources = {item.resource for item in summary.checks}
        missing = sorted(
            {
                "Addr",
                "Command",
                "DNS",
                "File",
                "Group",
                "HTTP",
                "Interface",
                "KernelParam",
                "Mount",
                "Package",
                "Port",
                "Process",
                "Service",
                "User",
            }
            - resources
        )
        if missing:
            raise GossError("goss output missed resource types: " + ", ".join(missing))
        result.steps.append(
            Step(
                name="goss-validate",
                status="ok",
                detail=f"Failed: 0; {summary.count} checks",
                elapsed_ms=int((time.perf_counter() - started) * 1000),
            )
        )

        started = time.perf_counter()
        code, out, err = run_command(
            client, "bash -s", timeout=60, stdin_text=_goss_cli(paths) + "\n"
        )
        combined = (out + "\n" + err).strip()
        if code != 0 or "goss-cli-ok" not in out:
            raise GossError(combined[-800:] or "goss CLI commands failed")
        result.steps.append(
            Step(
                name="goss-cli",
                status="ok",
                detail="render/add/autoadd/serve localhost",
                elapsed_ms=int((time.perf_counter() - started) * 1000),
            )
        )
        result.ok = True
        return result
    except Exception as exc:  # noqa: BLE001
        result.error = str(exc)
        result.steps.append(Step(name="error", status="fail", detail=str(exc)))
        return result
    finally:
        cleaned = True
        detail = "temp files removed; VM left running"
        if client is not None:
            try:
                if paths is not None:
                    code, _out, err = run_command(
                        client,
                        (
                            f"if [ -f {paths.serve_pid} ]; then "
                            f'kill "$(cat {paths.serve_pid})" >/dev/null 2>&1 || true; '
                            f"fi; "
                            f"rm -rf -- {paths.directory}"
                        ),
                        timeout=20,
                    )
                    if code != 0:
                        cleaned = False
                        detail = err or "failed to remove temp files"
            except GuardError as exc:
                cleaned = False
                detail = str(exc)
            client.close()
        result.cleaned_up = cleaned
        result.steps.append(
            Step(name="cleanup", status="ok" if cleaned else "fail", detail=detail)
        )
        _set_lanes(result)
