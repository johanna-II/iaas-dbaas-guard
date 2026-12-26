# Test strategy

## Goals

- Pin the six-step mock rail: `tempest-api` → `create-dbaas` → `wait-stable` → `find-vm` → `goss-validate` → `cleanup`.
- Keep Tempest and goss as separate lanes, with named failing checks (`identity.issue_token`, `pg_isready` / `mysqladmin ping`).
- Prove cleanup still runs after a failed mock cycle.
- Guard the published OpenAPI paths against Flask and Worker routes.
- Keep mock results labeled `mock-simulated`.
- Fail CI when mock coverage of `src/guard` and `src/mock_server` drops below 80%.

## Non-goals

- Running the Tempest suite or calling OpenStack from this repository’s default CI.
- Browser end-to-end tests of the Next.js UI.
- Worker behavior tests (the Worker has type-check only).
- Treating Docker live as an OpenStack or DBaaS control plane.
- Publishing `quality.json` as a live CI badge.

## Pyramid actually used

| Layer | Path | Count source | What it pins down |
|-------|------|--------------|-------------------|
| Unit | `tests/unit` | `pytest --collect-only` | Lifecycle, engines, CLI, store, mock Tempest oracle, mock goss oracle, goss parser, redaction, live helpers |
| Integration | `tests/integration` | collect-only | Flask mock API, HTTP `GuardClient` cycle, scenarios, OpenAPI served |
| Contracts | `tests/contracts` | collect-only | OpenAPI YAML equals `web/public/openapi.yaml`; documented paths exist on Flask and Worker |
| Performance | `tests/performance` | collect-only | In-process Flask latency budgets for health, create, poll, run, catalogs |
| Security | `tests/security` | collect-only | No PEM files, redaction, rejected bad engine strings, compose secrets stay local stand-in values |
| Live | `tests/live` | collect-only | Docker live postgres cycle. Skipped unless Docker is available. Default CI does not run this layer |

The pyramid is unit-heavy. Integration tests drive Flask. There is no Cypress/Playwright suite and no Worker test runner.

## CI vs skipped

| Workflow | Runs | Skips / does not cover |
|----------|------|------------------------|
| `.github/workflows/ci.yml` | ruff, mypy, pytest `tests/unit tests/integration tests/contracts tests/security tests/performance --mode mock` with coverage | `tests/live`, Worker behavior, web UI, live Tempest |
| `.github/workflows/frontend-ci.yml` | `npm run type-check`, `npm run lint`, `npm run build` | Browser flows, visual checks |
| `.github/workflows/security.yml` | bandit, pip-audit, detect-secrets, `tests/security` | Application e2e |
| `.github/workflows/live-docker.yml` | Optional `workflow_dispatch` / weekly: CLI Docker live postgres and mysql | Default PR CI; live Tempest |

Default pull-request CI is mock pytest plus frontend type-check/lint/build.

## Oracles

**Mock Tempest.** `simulate_tempest(scenario=…)` loads `specs/tempest/catalog.yaml`. Every catalog row passes unless `scenario == "tempest-fail"`, which fails `identity.issue_token` and leaves the other rows passing. The simulator does not call `POST /api/identity/tokens`, `GET /api/iaas/instances`, `GET /api/network`, `GET /api/engines`, or `GET /health`. Those paths are catalog metadata and standalone mock endpoints.

**Mock goss.** `simulate_goss(...)` loads `specs/goss/postgres.yaml` or `mysql.yaml`. Command checks pass when the instance is STABLE, except `goss-fail`, which fails the engine ready/ping check. Port `tcp:2222` and process `sshd` pass when a VM id is present. Output is rendered in goss documentation style with `Count` / `Failed`.

**Live goss.** Docker live copies the same YAML to the VM and runs the real `goss` binary. The parser in `guard.goss_result` reads the last `Failed:` summary.

**Live Tempest.** `tempest-preflight` reports whether a `tempest` binary and `OS_*` variables exist. It does not start Tempest and does not create resources.

**Engine table.** `src/guard/engines.py` is the Python source of engine IDs. Flask `catalog.py` and the Worker keep their own copies.

## Fixtures

- `tests/conftest.py` — `--mode mock|live`, `--use-mock` alias
- `tests/integration/conftest.py` — in-memory `Store` and Flask test client
- `tests/integration/test_http_client.py` — Werkzeug server on an ephemeral port for `GuardClient`
- `live/docker-compose.yml` — stand-in services for Docker live
- Scenario header `X-Mock-Scenario` or JSON `scenario` selects the mock path

## Mock vs live vs preflight

| Path | Tempest | goss | Control plane |
|------|---------|------|---------------|
| Mock CLI / Flask / Worker / web | Catalog keyed by scenario. Labeled `mock-simulated` | Spec evaluated against mock DBaaS/VM state. Labeled `mock-simulated` | In-memory or Worker maps |
| Docker live CLI | Skipped. Preflight note only | Real goss over SSH | Compose stand-in |
| Live Tempest | Documented operator path | Not part of preflight | Existing OpenStack cloud |
| OCI | Deferred | Deferred | No resources created |

## How `quality.json` is produced

1. Run `pytest <layer> --collect-only -q` for unit, integration, contracts, performance, security, and live.
2. Write the counts into `web/public/quality.json` with `generatedAt` and `commit`.
3. The `/quality` page reads that file at build time.

The inventory is a snapshot of collected cases. It does not record pass/fail, coverage, or the latest GitHub Actions conclusion.

Current snapshot after local collect on this tree: 91 unit, 32 integration, 8 contracts, 9 performance, 10 security, 1 live, **151** total.

## Known gaps

- Worker TypeScript lifecycle, CORS, and scenario handling have no automated behavior tests.
- The Next.js UI has no e2e or component tests. Frontend CI stops at type-check, lint, and build.
- Live Tempest is preflight only. No job executes `tempest run`.
- `tests/live` is outside default CI. Docker live coverage depends on the optional workflow or a local daemon.
- Three mock control planes can drift. Contract tests check routes, not payload parity.
- Mock Tempest catalog paths are not exercised as HTTP calls during `POST /api/tempest/validate`.
- `quality.json` can lag the tree until someone recollects pytest.

## Local commands

```bash
python -m pytest tests/unit tests/integration tests/contracts tests/security tests/performance --mode mock
python -m pytest tests/unit --collect-only -q --mode mock
cd web && npm run type-check && npm run lint
```
