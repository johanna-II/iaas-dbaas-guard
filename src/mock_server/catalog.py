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
    {
        "id": "ok",
        "description": "DBaaS reaches STABLE, VM is found, goss reports Failed: 0",
        "expectedStop": None,
        "expectedEnd": "Tempest pass; STABLE, VM found, goss Failed: 0; cleanup",
    },
    {
        "id": "provision-fail",
        "description": "DBaaS ends in FAIL_TO_CREATE",
        "expectedStop": "wait-stable",
        "expectedEnd": "fail at wait-stable: FAIL_TO_CREATE",
    },
    {
        "id": "connect-fail",
        "description": "DBaaS ends in FAIL_TO_CONNECT",
        "expectedStop": "wait-stable",
        "expectedEnd": "fail at wait-stable: FAIL_TO_CONNECT",
    },
    {
        "id": "slow",
        "description": "Provisioning takes extra polls before STABLE",
        "expectedStop": None,
        "expectedEnd": "Tempest pass after extra polls: STABLE, VM found, Failed: 0",
    },
    {
        "id": "quota",
        "description": "Create is rejected with HTTP 429",
        "expectedStop": "create-dbaas",
        "expectedEnd": "fail at create-dbaas: HTTP 429",
    },
    {
        "id": "iaas-missing",
        "description": "DBaaS is STABLE but no matching IaaS VM exists",
        "expectedStop": "find-vm",
        "expectedEnd": "fail at find-vm: missing VM",
    },
    {
        "id": "goss-fail",
        "description": "goss fails pg_isready or mysqladmin ping; cleanup still runs",
        "expectedStop": "goss-validate",
        "expectedEnd": "Tempest pass; fail at goss-validate: pg_isready or mysqladmin ping; cleanup runs",
    },
    {
        "id": "tempest-fail",
        "description": "Tempest identity.issue_token fails; goss is skipped; cleanup still runs",
        "expectedStop": "tempest-api",
        "expectedEnd": "fail at tempest-api: identity.issue_token; goss skipped",
    },
]

REGIONS = ["kr", "jp", "us", "eu"]
FLAVORS = ["db.small", "db.medium"]


def scenario_ids() -> set[str]:
    ids: set[str] = set()
    for item in SCENARIOS:
        if not isinstance(item, dict):
            continue
        value = item.get("id")
        if isinstance(value, str):
            ids.add(value)
    return ids


def resolve_engine(value: str) -> dict[str, object] | None:
    for engine in ENGINES:
        if value in {engine["engineId"], engine["alias"]}:
            return engine
    return None
