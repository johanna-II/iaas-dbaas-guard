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
    assert [item.id for item in checks] == ["postgres-ready", "postgres-select", "tcp:2222", "sshd"]
    assert checks[0].status == "fail"
    assert parse_goss_output(text).failed_ids == ("postgres-ready",)
