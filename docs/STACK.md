# Technology stack

This file maps runtimes, languages, and quality tools to the versions the repo actually declares or locks. Live counts of pytest cases live in `web/public/quality.json`. That file is a checked-in inventory, not a live CI badge.

## Runtime map

| Runtime | Where it runs | Role |
|---------|----------------|------|
| Python CLI (`python -m guard`) | Local / CI | Mock lifecycle, Docker live goss, GCP live goss, Tempest preflight |
| Flask mock API | Local (`:5000` default; preview often `:5001`) | HTTP mock control plane for `GuardClient` and local web |
| Python in-process store | Local CLI `--mode mock` with no `--base-url`; Flask `POST /api/runs` | Same Python lifecycle, no HTTP hop |
| Cloudflare Worker (`workers/guard-api`) | Deployed mock API | Public web backend. Mock only |
| Next.js web | Vercel and local preview | Mock QA bench. Talks to the Worker (deployed) or Flask (local) |
| Docker Compose stand-in | Local CLI `--mode live --target docker`; optional `live-docker.yml` | sshd VM + PostgreSQL/MySQL. Real goss over SSH |
| GCP IaaS guest | Local CLI `--mode live --target gcp` | Existing VM, localhost PostgreSQL, real goss over SSH. VM is not deleted |
| Live Tempest | Operator path | Preflight only in this release. Needs an existing OpenStack cloud |
| OCI | Deferred | This release creates no cloud account or resource |

Web and Worker are mock-only. They do not open SSH, run the goss binary, run the Tempest suite, or call OpenStack.

## Languages and frameworks

Versions below come from lockfiles unless noted. `requirements.txt` uses lower bounds, so a fresh CI install can resolve newer patches.

| Layer | Technology | Version used |
|-------|------------|--------------|
| Harness / mock API | Python | 3.12 (`pyproject.toml` `^3.12`; CI `3.12`) |
| HTTP client | requests | 2.34.2 (`poetry.lock`) |
| Local mock API | Flask | 3.1.3 (`poetry.lock`) |
| CORS on Flask | flask-cors | 6.0.5 (`poetry.lock`) |
| Catalogs and goss specs | PyYAML | 6.0.5 (`poetry.lock`) |
| Docker / GCP live SSH | paramiko | 5.1.0 (`poetry.lock`) |
| Web UI | Next.js | 16.5.3 (`web/package-lock.json`; `package.json` `^16.1.1`) |
| Web UI | React / react-dom | 19.3.1 (`web/package-lock.json`) |
| Web UI | TypeScript | 6.0.3 (`web/package-lock.json`) |
| Web UI | Tailwind CSS | 4.3.5 (`web/package-lock.json`) |
| Edge mock API | Hono | 4.13.28 (`workers/guard-api/package-lock.json`) |
| Edge mock API | TypeScript | 6.0.3 (`workers/guard-api/package-lock.json`) |
| Edge tooling | Wrangler | 4.177.0 (`workers/guard-api/package-lock.json`) |
| Frontend CI Node | Node.js | 22 (`.github/workflows/frontend-ci.yml`) |
| Docker stand-in images | postgres / mysql | `postgres:16-alpine`, `mysql:8.4` (`live/docker-compose.yml`) |

## Quality tools

| Tool | Version | Where it runs |
|------|---------|----------------|
| pytest | 9.2.0 (`poetry.lock`) | CI `ci.yml`; local |
| pytest-cov | 6.3.0 | CI coverage gate `>= 80` |
| pytest-timeout | 2.4.0 | Per-test timeout 60s (live smoke 300s) |
| ruff | 0.17.8 | CI `ruff check src tests` |
| mypy | 1.20.2 (`poetry.lock`) | CI `mypy src/guard src/mock_server` |
| ESLint + eslint-config-next | 9.39.5 / 16.5.3 | Frontend CI |
| bandit | 1.9.4 | `security.yml` |
| detect-secrets | 1.5.0 | `security.yml` |
| pip-audit | 2.10.1 | Declared in `security.yml`. This docs pass did not run it |

## Deployed vs local-only

| Surface | Deployed | Local-only |
|---------|----------|------------|
| Next.js mock UI | https://iaas-dbaas-guard.vercel.app | `web` preview, often `:3011` |
| Worker mock API | https://guard-api.janetheglory.workers.dev | `wrangler dev` |
| Flask mock API | No | Yes |
| Python CLI mock | No | Yes |
| Docker live goss | No (scheduled workflow is optional and operator-run) | Yes, CLI |
| GCP live goss | No | Yes, CLI against an existing VM |
| Live Tempest execution | No | Preflight CLI only in this repo |
| OCI | No | Deferred |

## Catalogs

| File | Role |
|------|------|
| `specs/tempest/catalog.yaml` | Bounded Tempest-style rows. Mock evaluation keys off the scenario |
| `specs/tempest/tempest.conf` | Config template. Credentials stay in the environment |
| `specs/goss/postgres.yaml`, `specs/goss/mysql.yaml` | Real goss files. Docker live executes them. Mock goss loads the same checks and evaluates them against mock DBaaS/VM state |
| `specs/goss/gcp-postgres.yaml`, `specs/goss/gcp-include.yaml` | GCP live goss files. All resource types, localhost PostgreSQL, `gossfile` include |
| Engine table in `src/guard/engines.py` | Static list of five engine IDs plus legacy aliases |

There is no plugin marketplace. Engines, scenarios, Tempest rows, and goss checks are static tables and YAML catalogs.
