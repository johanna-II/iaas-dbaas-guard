# Scenarios

Send `X-Mock-Scenario` or `--scenario`.

| ID | DBaaS | VM | goss | Cycle |
|----|-------|----|------|-------|
| `ok` | STABLE | found | Failed: 0 | pass |
| `provision-fail` | FAIL_TO_CREATE | none | skipped | fail |
| `connect-fail` | FAIL_TO_CONNECT | none | skipped | fail |
| `slow` | STABLE after extra polls | found | Failed: 0 | pass |
| `quota` | create HTTP 429 | none | skipped | fail |
| `iaas-missing` | STABLE | missing | skipped | fail |
| `goss-fail` | STABLE | found | Failed: 1 | fail |

Every cycle attempts cleanup, including failures.

## Engine cases

Each original numeric case is kept as an alias:

- `5633` → `postgres-public`
- `5715` → `postgres-private`
- `5719` → `mysql-public`
- `5726` → `mysql-private`
- `8018` → `mysql-ha`

Regions: `kr`, `jp`, `us`, `eu`. Flavors: `db.small`, `db.medium`. Network: `PUBLIC` or `PRIVATE`.
