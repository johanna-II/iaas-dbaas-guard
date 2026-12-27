"""Parse goss summary lines and documentation-style check rows."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

FAILED_RE = re.compile(r"Failed:\s+(\d+)")
COUNT_RE = re.compile(r"Count:\s+(\d+)")
ANSI_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")
RESOURCE_NAMES = (
    "Addr|Command|DNS|File|Gossfile|Group|HTTP|Interface|"
    "KernelParam|Mount|Package|Port|Process|Service|User"
)
CHECK_RE = re.compile(
    rf"^({RESOURCE_NAMES}):\s+(.*):\s+([^:]+):\s+"
    r"((?:matches expectation|doesn't match|does not match|skipped).*)$"
)
EXPECTED_RE = re.compile(r"expected:\s+(\[[^\]]+\]|\S+)")
FOUND_RE = re.compile(r"found:\s+(\[[^\]]+\]|\S+)")
MATCH_RE = re.compile(r"matches expectation:\s+(.+)$")
FAILURE_HEADER_RE = re.compile(rf"^({RESOURCE_NAMES}):\s+(.*):\s+([^:]+):$")


@dataclass(frozen=True)
class GossCheck:
    """One parsed goss check row."""

    id: str
    title: str
    expected: str
    actual: str
    status: str
    resource: str = ""
    resource_id: str = ""
    attr: str = ""


@dataclass(frozen=True)
class GossSummary:
    """Counts extracted from goss stdout."""

    count: int
    failed: int
    raw: str
    checks: tuple[GossCheck, ...] = field(default_factory=tuple)

    @property
    def ok(self) -> bool:
        return self.failed == 0

    @property
    def failed_ids(self) -> tuple[str, ...]:
        return tuple(item.id for item in self.checks if item.status == "fail")


def strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences from SSH output."""
    return ANSI_RE.sub("", text)


def _title_for(check_id: str, attr: str) -> str:
    titles = {
        "postgres-ready": "pg_isready",
        "postgres-select": "SELECT 1",
        "mysql-ping": "mysqladmin ping",
        "mysql-select": "SELECT 1",
        "image-os-release": "OS release identified",
        "image-packages": "Package database consistent",
        "image-services": "No failed system services",
        "ntp-enabled": "NTP enabled",
        "ntp-synchronized": "Clock synchronized",
    }
    base = titles.get(check_id, check_id)
    if check_id in titles:
        return base
    return f"{base} {attr}".strip()


def _token(raw: str) -> str:
    value = raw.strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1].strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def parse_goss_checks(text: str) -> tuple[GossCheck, ...]:
    """Parse documentation-style goss check lines when present."""
    checks: list[GossCheck] = []
    repeated = False
    lines = strip_ansi(text).splitlines()
    index = -1
    while index + 1 < len(lines):
        index += 1
        raw_line = lines[index]
        line = raw_line.strip()
        if line == "Failures/Skipped:":
            repeated = True
            continue
        header = FAILURE_HEADER_RE.match(line)
        if (
            header
            and index + 1 < len(lines)
            and lines[index + 1].strip() in {"Expected", "Error"}
        ):
            resource, check_id, attr = header.groups()
            kind = lines[index + 1].strip()
            index += 2
            body: list[str] = []
            while index < len(lines):
                current = lines[index]
                stripped = current.strip()
                if (
                    not stripped
                    or CHECK_RE.match(stripped)
                    or FAILURE_HEADER_RE.match(stripped)
                    or stripped == "Failures/Skipped:"
                    or stripped.startswith(("Total Duration:", "Count:"))
                ):
                    index -= 1
                    break
                body.append(current)
                index += 1
            actual_value = ""
            expected_value = ""
            if kind == "Error":
                actual_value = " ".join(part.strip() for part in body)
            else:
                split = next(
                    (
                        i
                        for i, part in enumerate(body)
                        if part and not part[0].isspace()
                    ),
                    len(body),
                )
                # Gomega reports the observed value first, then the expected value.
                actual_value = " ".join(part.strip() for part in body[:split])
                expected_value = " ".join(
                    part.strip() for part in body[split + 1 : split + 2]
                )
            failure = GossCheck(
                id=f"{resource}:{check_id}:{attr}",
                title=_title_for(check_id, attr),
                expected=f"{attr} {_token(expected_value)}".strip(),
                actual=f"{attr} {_token(actual_value)}".strip(),
                status="fail",
                resource=resource,
                resource_id=check_id,
                attr=attr,
            )
            if not repeated or failure.id not in {item.id for item in checks}:
                checks.append(failure)
            continue
        if repeated:
            continue
        match = CHECK_RE.match(line)
        if not match:
            continue
        resource = match.group(1)
        check_id = match.group(2)
        attr = match.group(3)
        outcome = match.group(4)
        expected_match = EXPECTED_RE.search(outcome) or MATCH_RE.search(outcome)
        found_match = FOUND_RE.search(outcome) or MATCH_RE.search(outcome)
        expected_token = _token(expected_match.group(1)) if expected_match else ""
        found_token = _token(found_match.group(1)) if found_match else ""
        failed = "doesn't match" in outcome or "does not match" in outcome
        expected = f"{attr} {expected_token}".strip()
        actual = f"{attr} {found_token or expected_token}".strip()
        checks.append(
            GossCheck(
                id=f"{resource}:{check_id}:{attr}",
                title=_title_for(check_id, attr),
                expected=expected,
                actual=actual,
                status="fail" if failed else "pass",
                resource=resource,
                resource_id=check_id,
                attr=attr,
            )
        )
    return tuple(checks)


def parse_goss_output(text: str) -> GossSummary:
    """Parse the last Count/Failed summary from goss output."""
    cleaned = strip_ansi(text)
    failed_matches = FAILED_RE.findall(cleaned)
    count_matches = COUNT_RE.findall(cleaned)
    if not failed_matches:
        raise ValueError("goss output did not contain a Failed: summary")
    failed = int(failed_matches[-1])
    count = int(count_matches[-1]) if count_matches else 0
    return GossSummary(
        count=count,
        failed=failed,
        raw=cleaned,
        checks=parse_goss_checks(cleaned),
    )
