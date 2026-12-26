"""Static catalog shared by the Flask mock API."""

from __future__ import annotations

ENGINES = [
    {
        "engineId": "postgres-public",
        "alias": "5633",
        "family": "postgresql",
        "networkType": "PUBLIC",
        "port": 5432,
        "description": "PostgreSQL with a public endpoint",
    },
    {
        "engineId": "postgres-private",
        "alias": "5715",
        "family": "postgresql",
        "networkType": "PRIVATE",
        "port": 5432,
        "description": "PostgreSQL with a private endpoint",
    },
    {
        "engineId": "mysql-public",
        "alias": "5719",
        "family": "mysql",
        "networkType": "PUBLIC",
        "port": 3306,
        "description": "MySQL with a public endpoint",
    },
    {
        "engineId": "mysql-private",
        "alias": "5726",
        "family": "mysql",
        "networkType": "PRIVATE",
        "port": 3306,
        "description": "MySQL with a private endpoint",
    },
    {
        "engineId": "mysql-ha",
        "alias": "8018",
        "family": "mysql",
        "networkType": "PUBLIC",
        "port": 3306,
        "description": "MySQL high-availability pair",
    },
]

SCENARIOS = [
    {"id": "ok", "description": "DBaaS reaches STABLE, VM is found, goss reports Failed: 0"},
    {"id": "provision-fail", "description": "DBaaS ends in FAIL_TO_CREATE"},
    {"id": "connect-fail", "description": "DBaaS ends in FAIL_TO_CONNECT"},
    {"id": "slow", "description": "Provisioning takes extra polls before STABLE"},
    {"id": "quota", "description": "Create is rejected with HTTP 429"},
    {"id": "iaas-missing", "description": "DBaaS is STABLE but no matching IaaS VM exists"},
    {"id": "goss-fail", "description": "SSH/goss runs but reports Failed: 1"},
]

REGIONS = ["kr", "jp", "us", "eu"]
FLAVORS = ["db.small", "db.medium"]


def resolve_engine(value: str) -> dict[str, object] | None:
    for engine in ENGINES:
        if value in {engine["engineId"], engine["alias"]}:
            return engine
    return None
