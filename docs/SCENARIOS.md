# Scenarios

Send `X-Mock-Scenario` or `--scenario`.

| ID | Tempest | DBaaS | VM | goss | Cycle |
|----|---------|-------|----|------|-------|
| `ok` | pass | STABLE | found | Failed: 0 | pass |
| `provision-fail` | pass | FAIL_TO_CREATE | none | skipped | fail |
| `connect-fail` | pass | FAIL_TO_CONNECT | none | skipped | fail |
| `slow` | pass | STABLE after extra polls | found | Failed: 0 | pass |
| `quota` | pass | create HTTP 429 | none | skipped | fail |
| `iaas-missing` | pass | STABLE | missing | skipped | fail |
| `goss-fail` | pass | STABLE | found | Failed: 1 (`postgres-ready` or `mysql-ping`) | fail |
| `tempest-fail` | fail (`identity.issue_token`) | none | none | skipped | fail |

Every cycle attempts cleanup, including failures. A mock Tempest result is not a real Tempest cloud run.

## Engine cases

Each original numeric case is kept as an alias:

- `5633` → `postgres-public`
- `5715` → `postgres-private`
- `5719` → `mysql-public`
- `5726` → `mysql-private`
- `8018` → `mysql-ha`

Regions: `kr`, `jp`, `us`, `eu`. Flavors: `db.small`, `db.medium`. Network: `PUBLIC` or `PRIVATE`.
