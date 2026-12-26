"""Parse goss summary lines."""

from __future__ import annotations

import re
from dataclasses import dataclass

FAILED_RE = re.compile(r"Failed:\s+(\d+)")
COUNT_RE = re.compile(r"Count:\s+(\d+)")
ANSI_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")


@dataclass(frozen=True)
class GossSummary:
    """Counts extracted from goss stdout."""

    count: int
    failed: int
    raw: str

    @property
    def ok(self) -> bool:
        return self.failed == 0


def strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences from SSH output."""
    return ANSI_RE.sub("", text)


def parse_goss_output(text: str) -> GossSummary:
    """Parse the last Count/Failed summary from goss output."""
    cleaned = strip_ansi(text)
    failed_matches = FAILED_RE.findall(cleaned)
    count_matches = COUNT_RE.findall(cleaned)
    if not failed_matches:
        raise ValueError("goss output did not contain a Failed: summary")
    failed = int(failed_matches[-1])
    count = int(count_matches[-1]) if count_matches else 0
    return GossSummary(count=count, failed=failed, raw=cleaned)
