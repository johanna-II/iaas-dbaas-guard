import pytest

from guard.goss_result import parse_goss_checks, parse_goss_output, strip_ansi


@pytest.mark.unit
def test_parse_pass() -> None:
    summary = parse_goss_output("Count: 4, Failed: 0, Skipped: 0\n")
    assert summary.ok
    assert summary.failed == 0
    assert summary.count == 4


@pytest.mark.unit
def test_parse_fail() -> None:
    summary = parse_goss_output("Count: 4, Failed: 2, Skipped: 0")
    assert not summary.ok
    assert summary.failed == 2


@pytest.mark.unit
def test_parse_uses_last_summary() -> None:
    text = "Failed: 9\nCount: 3, Failed: 0, Skipped: 0"
    assert parse_goss_output(text).failed == 0


@pytest.mark.unit
def test_parse_missing_summary() -> None:
    with pytest.raises(ValueError, match="Failed"):
        parse_goss_output("all good")


@pytest.mark.unit
def test_strip_ansi() -> None:
    assert strip_ansi("\x1b[32mFailed: 0\x1b[0m") == "Failed: 0"


@pytest.mark.unit
def test_parse_with_ansi() -> None:
    summary = parse_goss_output("\x1b[31mCount: 1, Failed: 1, Skipped: 0\x1b[0m")
    assert summary.failed == 1


@pytest.mark.unit
def test_parse_documentation_checks() -> None:
    text = (
        "Command: postgres-ready: exit-status: doesn't match, expected: [0] found: [1]\n"
        "Command: postgres-select: exit-status: matches expectation: [0]\n"
        "Port: tcp:2222: listening: matches expectation: [true]\n"
        "Process: sshd: running: matches expectation: [true]\n"
        "Count: 4, Failed: 1, Skipped: 0\n"
    )
    checks = parse_goss_checks(text)
    assert [item.id for item in checks] == [
        "Command:postgres-ready:exit-status",
        "Command:postgres-select:exit-status",
        "Port:tcp:2222:listening",
        "Process:sshd:running",
    ]
    assert checks[0].status == "fail"
    assert parse_goss_output(text).failed_ids == ("Command:postgres-ready:exit-status",)


@pytest.mark.unit
def test_parse_multiline_goss_failures() -> None:
    text = (
        "Port: tcp:59999: listening:\n"
        "Expected\n    false\nto equal\n    true\n"
        "Command: cmd-out: exit-status:\n"
        "Error\n    Syntax Error: Missing required attribute\n"
        "Command: postgres-ready: exit-status: matches expectation: 0\n"
        "\nFailures/Skipped:\n\n"
        "Port: tcp:59999: listening:\n"
        "Expected\n    false\nto equal\n    true\n"
        "\nTotal Duration: 0.019s\n"
        "Count: 3, Failed: 2, Skipped: 0\n"
    )
    summary = parse_goss_output(text)
    assert [item.id for item in summary.checks] == [
        "Port:tcp:59999:listening",
        "Command:cmd-out:exit-status",
        "Command:postgres-ready:exit-status",
    ]
    assert summary.failed_ids == (
        "Port:tcp:59999:listening",
        "Command:cmd-out:exit-status",
    )
    assert summary.checks[0].expected == "listening true"
    assert summary.checks[0].actual == "listening false"
    assert (
        summary.checks[1].actual
        == "exit-status Syntax Error: Missing required attribute"
    )


@pytest.mark.unit
def test_parse_all_resource_documentation_lines() -> None:
    text = (
        "Addr: tcp://127.0.0.1:5432: reachable: matches expectation: true\n"
        "DNS: localhost: resolvable: matches expectation: true\n"
        'File: /usr/local/bin/goss: mode: matches expectation: "0755"\n'
        "Group: postgres: exists: matches expectation: true\n"
        "HTTP: https://deb.debian.org: status: matches expectation: 200\n"
        'Interface: lo: addrs: matches expectation: ["127.0.0.1/8"]\n'
        'KernelParam: kernel.ostype: value: matches expectation: "Linux"\n'
        'Mount: /: filesystem: matches expectation: "ext4"\n'
        "Package: postgresql: installed: matches expectation: true\n"
        "Service: ssh: running: matches expectation: true\n"
        'User: postgres: home: matches expectation: "/var/lib/postgresql"\n'
        "Count: 11, Failed: 0, Skipped: 0\n"
    )
    checks = parse_goss_checks(text)
    assert [item.resource for item in checks] == [
        "Addr",
        "DNS",
        "File",
        "Group",
        "HTTP",
        "Interface",
        "KernelParam",
        "Mount",
        "Package",
        "Service",
        "User",
    ]
    assert checks[2].expected == "mode 0755"
    assert checks[4].resource_id == "https://deb.debian.org"
    assert parse_goss_output(text).count == 11
