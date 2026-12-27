import json
from pathlib import Path

import pytest
import yaml

from guard.goss_result import parse_goss_output
from guard.live.gcp import (
    BASELINE_CHECKS,
    BOOTSTRAP,
    INCLUDE_PATH,
    ROOT,
    SERVE_ADDR,
    SPEC_PATH,
    gcp_settings,
    run_gcp_cycle,
)
from guard.models import RunRequest

GOSS_OK = """
Command: postgres-ready: exit-status: matches expectation: [0]
Command: postgres-select: exit-status: matches expectation: [0]
Port: tcp:22: listening: matches expectation: [true]
Port: tcp:5432: listening: matches expectation: [true]
Process: sshd: running: matches expectation: [true]
Process: postgres: running: matches expectation: [true]
Addr: tcp://127.0.0.1:5432: reachable: matches expectation: true
DNS: localhost: resolvable: matches expectation: true
File: /usr/bin/psql: exists: matches expectation: true
Group: postgres: exists: matches expectation: true
HTTP: https://deb.debian.org: status: matches expectation: 200
Interface: lo: exists: matches expectation: true
KernelParam: kernel.ostype: value: matches expectation: "Linux"
Mount: /: exists: matches expectation: true
Package: postgresql: installed: matches expectation: true
Service: postgresql: running: matches expectation: true
User: postgres: exists: matches expectation: true
Count: 17, Failed: 0, Skipped: 0
"""


class _FakeClient:
    def close(self) -> None:
        return None


def _request() -> RunRequest:
    return RunRequest(mode="live", target="gcp", engine="postgres-public", timeout_s=30)


@pytest.mark.unit
def test_gcp_spec_uses_localhost_and_port_22() -> None:
    text = SPEC_PATH.read_text(encoding="utf-8")
    include = INCLUDE_PATH.read_text(encoding="utf-8")
    assert "127.0.0.1" in text
    assert "tcp:22:" in text
    assert "tcp:2222:" not in text
    assert "-h postgres" not in text
    for key in (
        "addr:",
        "command:",
        "dns:",
        "file:",
        "gossfile:",
        "group:",
        "http:",
        "interface:",
        "kernel-param:",
        "mount:",
        "package:",
        "port:",
        "process:",
        "service:",
        "user:",
    ):
        assert key in text
    assert "/usr/bin/psql:" in include
    assert BOOTSTRAP.exists()
    assert INCLUDE_PATH.exists()
    assert SERVE_ADDR.startswith("127.0.0.1:")
    boot = BOOTSTRAP.read_text(encoding="utf-8")
    assert "listen_addresses = 'localhost'" in boot
    assert "DO \\$\\$" in boot
    assert "DBAAS_PASSWORD" in boot
    assert "standin-local-only" not in boot


@pytest.mark.unit
def test_gcp_requires_host(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    key = tmp_path / "id_test"
    key.write_text("dummy", encoding="utf-8")
    monkeypatch.setenv("GUARD_GCP_HOST", "")
    monkeypatch.setenv("GUARD_GCP_USER", "sample-user")
    monkeypatch.setenv("GUARD_GCP_KEY", str(key))
    result = run_gcp_cycle(_request(), "postgres-public", "5633", "PUBLIC")
    assert not result.ok
    assert "GUARD_GCP_HOST" in (result.error or "")
    assert result.cleaned_up


@pytest.mark.unit
def test_gcp_rejects_mysql(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GUARD_GCP_HOST", raising=False)
    result = run_gcp_cycle(
        RunRequest(mode="live", target="gcp", engine="mysql-public"),
        "mysql-public",
        "5719",
        "PUBLIC",
    )
    assert not result.ok
    assert "postgres" in (result.error or "")
    assert result.tempest_mode == "skipped"


@pytest.mark.unit
def test_gcp_settings_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GUARD_GCP_HOST", raising=False)
    monkeypatch.delenv("GUARD_GCP_USER", raising=False)
    monkeypatch.delenv("GUARD_GCP_KEY", raising=False)
    monkeypatch.delenv("GUARD_GCP_PORT", raising=False)
    settings = gcp_settings()
    assert settings["port"] == 22
    assert str(settings["key"]).endswith("google_compute_engine")


@pytest.mark.unit
def test_gcp_baseline_checks_are_recorded() -> None:
    commands = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))["command"]
    assert BASELINE_CHECKS <= commands.keys()
    for name in BASELINE_CHECKS:
        assert commands[name]["exit-status"] == 0
    assert "NTPSynchronized" in commands["ntp-synchronized"]["exec"]
    assert "-p NTP --value" in commands["ntp-enabled"]["exec"]

    sample = json.loads(
        (ROOT / "web" / "public" / "live-sample.json").read_text(encoding="utf-8")
    )
    baseline = [item for item in sample["goss_checks"] if item["kind"] == "baseline"]
    assert {item["id"] for item in baseline} == {
        f"Command:{name}:exit-status" for name in BASELINE_CHECKS
    }
    assert all(item["status"] == "pass" for item in baseline)
    parsed = parse_goss_output(sample["goss_output"])
    assert parsed.count == len(sample["goss_checks"]) == len(parsed.checks)


@pytest.mark.unit
@pytest.mark.parametrize("baseline_fails", [False, True])
def test_gcp_cycle_mocked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, baseline_fails: bool
) -> None:
    from guard.live import gcp as gcp_mod

    key = tmp_path / "id_test"
    key.write_text("dummy", encoding="utf-8")
    monkeypatch.setenv("GUARD_GCP_HOST", "203.0.113.10")
    monkeypatch.setenv("GUARD_GCP_USER", "sample-user")
    monkeypatch.setenv("GUARD_GCP_KEY", str(key))
    monkeypatch.setenv("GUARD_DB_PASSWORD", "unit-test-password")

    def fake_connect(*_args: object, **_kwargs: object) -> _FakeClient:
        return _FakeClient()

    commands: list[str] = []

    def fake_run(
        _client: object,
        command: str,
        timeout: float = 60.0,
        stdin_text: str | None = None,
    ) -> tuple[int, str, str]:
        del timeout
        commands.append(command)
        if command == "hostname":
            return 0, "gcp-guest\n", ""
        if command == "umask 077; mktemp -d":
            return 0, "/private-test/run\n", ""
        if command == "umask 077; cat > /private-test/run/goss.yaml":
            assert stdin_text is not None
            assert "/private-test/run/goss-include.yaml: {}" in stdin_text
            assert "__GUARD_INCLUDE__" not in stdin_text
        if 'printf %s "$HOME"' in command:
            return 0, "/home/sample-user", ""
        if "/private-test/run/bootstrap.sh" in command and "sudo bash" in command:
            return 0, "bootstrap-ok\n", ""
        if command.startswith("pg_isready"):
            return 0, "127.0.0.1:5432 - accepting connections\n", ""
        if "goss -g" in command and "validate -f documentation" in command:
            if baseline_fails:
                failure = (
                    "Command: ntp-synchronized: exit-status:\n"
                    "Expected\n    1\nto be numerically eq\n    0\n"
                )
                output = GOSS_OK.replace("Count: 17, Failed: 0, Skipped: 0", "")
                return (
                    1,
                    output
                    + failure
                    + "\nFailures/Skipped:\n\n"
                    + failure
                    + "Count: 18, Failed: 1, Skipped: 0\n",
                    "",
                )
            baseline = "".join(
                f"Command: {name}: exit-status: matches expectation: 0\n"
                for name in sorted(BASELINE_CHECKS)
            )
            return 0, baseline + GOSS_OK.replace("Count: 17", "Count: 22"), ""
        if command == "bash -s" and stdin_text and "goss-cli-ok" in stdin_text:
            return 0, "goss-cli-ok\n", ""
        return 0, "", ""

    monkeypatch.setattr(gcp_mod, "connect", fake_connect)
    monkeypatch.setattr(gcp_mod, "run_command", fake_run)
    result = run_gcp_cycle(_request(), "postgres-public", "5633", "PUBLIC")
    assert any("rm -rf -- /private-test/run" in command for command in commands)
    assert not any("/tmp/guard-" in command for command in commands)
    if baseline_fails:
        assert not result.ok
        assert result.goss_failed == 1
        assert "Command:ntp-synchronized:exit-status" in (result.error or "")
        failed = [item for item in result.goss_checks if item["status"] == "fail"]
        assert len(failed) == 1
        assert failed[0]["kind"] == "baseline"
        assert failed[0]["title"] == "Clock synchronized"
        assert result.cleaned_up
        assert result.lanes["goss"]["status"] == "fail"
        assert "goss-cli" not in [step.name for step in result.steps]
        return
    assert result.ok, result.error
    assert result.goss_failed == 0
    assert len([item for item in result.goss_checks if item["kind"] == "baseline"]) == 5
    assert result.vm_id == "gcp-guest"
    assert result.goss_spec == "specs/goss/gcp-postgres.yaml"
    assert result.cleaned_up
    names = [step.name for step in result.steps]
    assert "bootstrap" in names
    assert "goss-validate" in names
    assert "goss-cli" in names
    assert result.lanes["goss"]["status"] == "pass"
    assert result.lanes["tempest"]["status"] == "skip"
