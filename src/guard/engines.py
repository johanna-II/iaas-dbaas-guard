"""DBaaS engine catalog.

Readable IDs are the public names. Legacy numeric IDs from the original
harness remain as aliases only.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Engine:
    """A DBaaS engine case exercised by the harness."""

    engine_id: str
    alias: str
    family: str
    network_type: str
    port: int
    description: str


ENGINES: tuple[Engine, ...] = (
    Engine(
        engine_id="postgres-public",
        alias="5633",
        family="postgresql",
        network_type="PUBLIC",
        port=5432,
        description="PostgreSQL with a public endpoint",
    ),
    Engine(
        engine_id="postgres-private",
        alias="5715",
        family="postgresql",
        network_type="PRIVATE",
        port=5432,
        description="PostgreSQL with a private endpoint",
    ),
    Engine(
        engine_id="mysql-public",
        alias="5719",
        family="mysql",
        network_type="PUBLIC",
        port=3306,
        description="MySQL with a public endpoint",
    ),
    Engine(
        engine_id="mysql-private",
        alias="5726",
        family="mysql",
        network_type="PRIVATE",
        port=3306,
        description="MySQL with a private endpoint",
    ),
    Engine(
        engine_id="mysql-ha",
        alias="8018",
        family="mysql",
        network_type="PUBLIC",
        port=3306,
        description="MySQL high-availability pair",
    ),
)

_BY_ID = {engine.engine_id: engine for engine in ENGINES}
_BY_ALIAS = {engine.alias: engine for engine in ENGINES}

REGIONS = ("kr", "jp", "us", "eu")
FLAVORS = ("db.small", "db.medium")
NETWORK_TYPES = ("PUBLIC", "PRIVATE")
SCENARIOS = (
    "ok",
    "provision-fail",
    "connect-fail",
    "slow",
    "quota",
    "iaas-missing",
    "goss-fail",
    "tempest-fail",
)


def resolve_engine(value: str) -> Engine:
    """Resolve a readable engine ID or a legacy alias."""
    key = value.strip()
    if key in _BY_ID:
        return _BY_ID[key]
    if key in _BY_ALIAS:
        return _BY_ALIAS[key]
    known = ", ".join(engine.engine_id for engine in ENGINES)
    raise ValueError(f"unknown engine {value!r}; expected one of {known} or a legacy alias")


def engine_ids() -> tuple[str, ...]:
    """Return public engine IDs."""
    return tuple(engine.engine_id for engine in ENGINES)
