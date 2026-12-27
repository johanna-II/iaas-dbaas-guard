# iaas-dbaas-guard

QA platform for an IaaS VM that depends on a DBaaS instance.

This harness is Server Pre-QA / BVT: catch a broken IaaS or DBaaS intake build before deeper Server QA.

- **Tempest** tests OpenStack / IaaS APIs and the control plane.
- **goss** validates the guest VM after the instance and DBaaS dependency exist.

One run story: Tempest API checks, then DBaaS lifecycle, then goss guest checks, then cleanup. The UI reports which lane passed or failed.

**Names:** `dbaas` is the database service. `goss` is [goss-org/goss](https://github.com/goss-org/goss). Tempest is the OpenStack integration test suite.

## Architecture

`run_cycle()` dispatches by mode onto client adapters. Mock mode uses `InProcessClient` or HTTP `GuardClient` against a simulated IaaS/DBaaS control plane. Docker live uses `run_docker_cycle` because the stand-in has Compose, SSH, and real goss, and it is not a DBaaS API. GCP live uses `run_gcp_cycle` against an existing IaaS VM with localhost PostgreSQL and real goss over SSH. Tempest and goss catalogs are the oracles. Engines are a static table. Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

The public web UI and the Cloudflare Worker are mock-only. They do not open SSH, run the goss binary, run the Tempest suite, or call OpenStack.

## First release

| Mode | What runs |
|------|-----------|
| `--mode mock` (default) | In-process IaaS/DBaaS state machine. Tempest and goss checks are simulated. A mock Tempest result is labeled mock-simulated and is not a real Tempest cloud run. |
| `--mode live --target docker` | Local stand-in: sshd VM + PostgreSQL/MySQL, real goss over SSH, always cleaned up. Tempest lane skipped because Docker is a goss stand-in, not OpenStack. |
| `--mode live --target gcp` | Existing GCP IaaS VM. Localhost PostgreSQL stand-in, real goss over SSH. Tempest skipped. Cleanup leaves the VM running. |
| Live Tempest | Documented path. Requires an existing OpenStack cloud and `tempest`. Preflight does not create resources. |
| OCI | Deferred. This release creates no cloud account or resource. |

## Technology stack

| Layer | Technologies |
|-------|----------------|
| Harness | Python 3.12, requests, PyYAML, paramiko (Docker and GCP live SSH) |
| Local mock API | Flask, flask-cors |
| Web UI | Next.js 16, React 19, TypeScript, Tailwind CSS v4 |
| Edge mock API | Cloudflare Workers, Hono, Wrangler |
| Catalogs | `specs/tempest/catalog.yaml`, `specs/goss/*.yaml`, static engine table |
| Testing | pytest, pytest-cov, pytest-timeout |
| Quality | ruff, mypy, ESLint, bandit, detect-secrets |
| Live stand-in | Docker Compose, PostgreSQL 16, MySQL 8.4, goss over SSH |

Locked versions and the deployed vs local-only map: [docs/STACK.md](docs/STACK.md).

## Live URLs

- Web (mock only): https://iaas-dbaas-guard.vercel.app
- Mock API: https://guard-api.janetheglory.workers.dev/health
- Quality snapshot: https://iaas-dbaas-guard.vercel.app/quality

## Quick start (mock, end to end)

Python 3.12.

```bash
python -m pip install -r requirements.txt
$env:PYTHONPATH = "src"   # PowerShell; on bash: export PYTHONPATH=src
python -m guard run --mode mock
```

Expected last lines include both lanes, then:

```text
RESULT: PASS  Failed: 0
cleanup=ok
```

Optional mock HTTP API:

```bash
python -m mock_server.run_server
python -m guard run --mode mock --base-url http://127.0.0.1:5000
```

Failure scenarios:

```bash
python -m guard run --mode mock --scenario provision-fail
python -m guard run --mode mock --scenario goss-fail
python -m guard run --mode mock --scenario tempest-fail
python -m guard tempest-preflight
```

## Tests

CI (`ci.yml`) runs:

```bash
python -m pytest tests/unit tests/integration tests/contracts tests/security tests/performance --mode mock
```

| Layer | Path | CI |
|-------|------|----|
| Unit | `tests/unit` | Yes, mock |
| Integration | `tests/integration` | Yes, mock Flask |
| Contracts | `tests/contracts` | Yes, OpenAPI ↔ Flask/Worker routes |
| Performance | `tests/performance` | Yes, in-process latency budgets |
| Security | `tests/security` | Yes (`ci.yml` and `security.yml`) |
| Live Docker / GCP | `tests/live` | Skipped in default CI. Optional `live-docker.yml` runs the CLI stand-in. GCP live runs only when `GUARD_GCP_HOST` is set |
| Web | `web` | Frontend CI: type-check, lint, build. No browser e2e |
| Worker | `workers/guard-api` | Type-check script only. No behavior tests |

Strategy, oracles, and known gaps: [docs/TEST_STRATEGY.md](docs/TEST_STRATEGY.md). Inventory counts on `/quality` come from the checked-in `web/public/quality.json` snapshot.

## Docker live

Requires a running Docker engine. On Windows this means Docker Desktop with the WSL2/Hyper-V backend.

```bash
python -m guard run --mode live --target docker --engine postgres-public
python -m guard run --mode live --target docker --engine mysql-public
```

Compose always runs `down -v` in `finally`.

## GCP live

Uses an existing IaaS VM. Does not create Cloud SQL. PostgreSQL listens on localhost only.

```powershell
$env:PYTHONPATH = "src"
$env:GUARD_GCP_HOST = "<vm-external-ip>"
$env:GUARD_GCP_USER = "<ssh-user>"
$env:GUARD_GCP_KEY = "$env:USERPROFILE\.ssh\google_compute_engine"
python -m guard run --mode live --target gcp --engine postgres-public --timeout 180
```

The cycle installs PostgreSQL and goss on the guest when needed, runs `specs/goss/gcp-postgres.yaml` (guest baseline checks for OS release, package consistency, failed services, and NTP synchronization, plus all goss resource types and a `gossfile` include), then exercises `render`, `add`, `autoadd`, and localhost-only `serve`. Temp files are removed. The VM stays running.

## Web

```bash
cd web
npm install
npm run dev
```

The deployed UI talks to the mock Worker only. Point a local preview at Flask with `NEXT_PUBLIC_API_URL`.

## Docs

| Document | Purpose |
|----------|---------|
| [docs/STACK.md](docs/STACK.md) | Runtime map, versions, quality tools, deployed vs local-only |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Mode dispatch, adapters, catalogs, three mock control planes |
| [docs/TEST_STRATEGY.md](docs/TEST_STRATEGY.md) | Goals, pyramid, CI vs skipped, oracles, `quality.json`, gaps |
| [docs/SCENARIOS.md](docs/SCENARIOS.md) | Mock scenarios and engine aliases |
| [docs/TEMPEST.md](docs/TEMPEST.md) | Tempest lane, mock oracle, live preflight |
| [docs/openapi/guard-api.yaml](docs/openapi/guard-api.yaml) | Mock OpenAPI |
