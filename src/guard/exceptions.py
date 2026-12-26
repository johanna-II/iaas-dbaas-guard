"""Domain errors for the guard harness."""

from __future__ import annotations


class GuardError(Exception):
    """Base error for harness failures."""


class ConfigError(GuardError):
    """Invalid configuration or CLI arguments."""


class ProvisionError(GuardError):
    """DBaaS instance failed to become STABLE."""


class ConnectError(GuardError):
    """DBaaS instance reached FAIL_TO_CONNECT."""


class QuotaError(GuardError):
    """Provider refused the request because of quota."""


class IaasMissingError(GuardError):
    """No IaaS VM matched the DBaaS dependency."""


class GossError(GuardError):
    """goss validation reported one or more failures."""


class TempestError(GuardError):
    """Tempest API or control-plane checks reported one or more failures."""


class TimeoutExceeded(GuardError):
    """A wait loop exceeded its deadline."""


class LiveUnavailable(GuardError):
    """Docker live stand-in cannot run in this environment."""
