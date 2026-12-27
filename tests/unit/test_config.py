import pytest

from guard.config import validate_request_fields
from guard.exceptions import ConfigError


@pytest.mark.unit
def test_valid_mock() -> None:
    validate_request_fields("postgres-public", "kr", "db.small", "ok", None, "mock", None)


@pytest.mark.unit
@pytest.mark.parametrize("region", ["kr", "jp", "us", "eu"])
def test_regions(region: str) -> None:
    validate_request_fields("mysql-ha", region, "db.medium", "slow", "PUBLIC", "mock", None)


@pytest.mark.unit
def test_bad_region() -> None:
    with pytest.raises(ConfigError, match="region"):
        validate_request_fields("mysql-ha", "mars", "db.small", "ok", None, "mock", None)


@pytest.mark.unit
def test_bad_flavor() -> None:
    with pytest.raises(ConfigError, match="flavor"):
        validate_request_fields("mysql-ha", "kr", "db.xlarge", "ok", None, "mock", None)


@pytest.mark.unit
def test_bad_scenario() -> None:
    with pytest.raises(ConfigError, match="scenario"):
        validate_request_fields("mysql-ha", "kr", "db.small", "explode", None, "mock", None)


@pytest.mark.unit
def test_oci_deferred() -> None:
    with pytest.raises(ConfigError, match="OCI"):
        validate_request_fields("mysql-ha", "kr", "db.small", "ok", None, "live", "oci")


@pytest.mark.unit
def test_live_requires_target() -> None:
    with pytest.raises(ConfigError, match="target"):
        validate_request_fields("mysql-ha", "kr", "db.small", "ok", None, "live", None)


@pytest.mark.unit
def test_gcp_live_target_ok() -> None:
    validate_request_fields("postgres-public", "us", "db.small", "ok", None, "live", "gcp")


@pytest.mark.unit
def test_legacy_alias_ok() -> None:
    validate_request_fields("5633", "jp", "db.small", "ok", "PRIVATE", "mock", None)
