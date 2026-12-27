# Architecture

## Purpose

The platform runs two QA lanes in one cycle. Tempest covers OpenStack / IaaS APIs and the control plane. After the DBaaS instance is STABLE and the dependent VM exists, goss validates the guest. Cleanup always runs.

The design is a **mode-dispatched lifecycle** with **client adapters** and **static catalogs**. `run_cycle()` chooses the adapter from `mode` and `target`. Engines live in a static table, not a plugin loader.

## Context

```text
                 +---------------------------+
                 | Operator / CI / browser   |
                 +-------------+-------------+
                               |
          +--------------------+--------------------+
          |                    |                    |
          v                    v                    v
   CLI `guard run`      Next.js mock UI      pytest
          |                    |                    |
          |                    v                    |
          |            Worker or Flask              |
          |            mock HTTP API                |
          |                    |                    |
          +----------+---------+----------+---------+
                     |                    |
                     v                    v
              mock adapters         live adapters
         InProcessClient         run_docker_cycle
         GuardClient             run_gcp_cycle
                                 tempest-preflight
                     |                    |
                     v                    v
           catalogs + mock store    Docker stand-in / GCP VM
           Tempest YAML + goss YAML  SSH + real goss
```

Deployed public path: browser → Next.js on Vercel → Cloudflare Worker mock API.

Local CLI mock path: `run_cycle()` → `InProcessClient` → in-memory `Store`, unless `--base-url` selects `GuardClient`.

## Ports

The mock lifecycle talks to a small port. Any object with these methods can drive `_execute()`:

| Port method | Meaning |
|-------------|---------|
| `validate_tempest()` | Tempest-lane result for this cycle |
| `create_dbaas(body)` | Create a DBaaS instance |
| `metadata(instance_id)` | Poll instance status |
| `list_vms()` | List IaaS VMs for dependency match |
| `validate_goss(instance_id)` | Guest-lane result |
| `delete_dbaas(instance_id)` | Cleanup |

`GuardClient` also exposes HTTP helpers (`health`, `get_dbaas`) used by tests.

## Adapters

| Adapter | Selected when | What it talks to |
|---------|---------------|------------------|
| `InProcessClient` | `--mode mock` with an in-memory store, including Flask `POST /api/runs` | Python `Store`. No HTTP |
| `GuardClient` | `--mode mock --base-url …` | Flask or Worker HTTP mock. Sends `X-Mock-Scenario` |
| `run_docker_cycle` | `--mode live --target docker` | Docker Compose, Paramiko SSH, real `goss` binary |
| `run_gcp_cycle` | `--mode live --target gcp` | Existing GCP IaaS VM, localhost PostgreSQL, Paramiko SSH, real `goss` binary |

`run_cycle()` validates request fields, resolves the engine from the static table, then dispatches:

1. `mode == live` and `target == gcp` → `run_gcp_cycle`
2. `mode == live` → `run_docker_cycle`
3. otherwise, `store` present → `InProcessClient`
4. otherwise, `base_url` present → `GuardClient`
5. otherwise, a fresh in-process `Store`

OCI `--target oci` is rejected. This release creates no cloud account. GCP live talks only to a VM the operator already created.

## Why Docker live does not reuse the mock step machine

Mock `_execute()` walks the six-step rail: `tempest-api` → `create-dbaas` → `wait-stable` → `find-vm` → `goss-validate` → `cleanup`. That rail assumes a DBaaS control plane that can create instances, poll STABLE, and attach a VM.

Docker live is a **goss stand-in**, not OpenStack and not a DBaaS API. It:

- records `tempest-api` as skip, because Docker is not an OpenStack control plane
- runs `docker compose up` for sshd plus PostgreSQL or MySQL
- waits for compose health and SSH
- copies the real goss YAML onto the VM and runs the `goss` binary
- always runs `compose down -v` in `finally`

Reusing the mock store here would report simulated PENDING/STABLE states as if they were live provisioning. The live adapter therefore has its own step list (`tempest-api` skip, `compose-up`, `wait-stable`, `ssh`, `goss-validate`, `cleanup`).

## Why GCP live does not reuse the mock step machine

GCP live is an **existing IaaS guest sample**, not Cloud SQL and not a DBaaS API. It:

- records `tempest-api` as skip, because GCP is not an OpenStack control plane
- SSHs to `GUARD_GCP_HOST` with `GUARD_GCP_USER` and `GUARD_GCP_KEY`
- bootstraps localhost PostgreSQL and the goss binary when needed
- waits until `pg_isready` succeeds on `127.0.0.1:5432`
- copies `specs/goss/gcp-postgres.yaml` and `specs/goss/gcp-include.yaml` onto the VM and runs the `goss` binary
- validates every goss resource type, then runs `render`, `add`, `autoadd`, and `serve` on `127.0.0.1` only
- removes temp files in `finally` and leaves the VM running

The GCP goss file checks localhost PostgreSQL plus guest resources. Docker specs stay on the Compose hostnames and `tcp:2222`.

## Catalogs as oracles

| Catalog | Mock oracle | Live oracle |
|---------|-------------|-------------|
| `specs/tempest/catalog.yaml` | Load the five rows. Pass every row unless the scenario is `tempest-fail`, which fails `identity.issue_token`. The simulator keys off the scenario. It does not call `POST /api/identity/tokens` or the other listed paths | Full Tempest against a cloud the operator already has. This repo only runs `tempest-preflight` |
| `specs/goss/*.yaml` | Load command/port/process checks. Command checks pass when the instance is STABLE, except `goss-fail`, which fails `pg_isready` or `mysqladmin ping`. Port/process checks pass when a VM id is present | Docker live executes `postgres.yaml` / `mysql.yaml`. GCP live executes `gcp-postgres.yaml` and `gcp-include.yaml` |
| Engine table | Five IDs and legacy aliases | Same IDs select Postgres vs MySQL compose services |

`POST /api/identity/tokens` and `GET /api/network` exist on the mock APIs as standalone endpoints. Mock Tempest validation does not invoke them.

## Three mock control planes

The same mock story is implemented three times:

| Plane | Language | Used by |
|-------|----------|---------|
| Python in-process | `mock_server.store.Store` + `InProcessClient` | CLI mock default; Flask `POST /api/runs` |
| Flask HTTP | `src/mock_server/app.py` | CLI `--base-url`; integration tests; local web when pointed at Flask |
| Worker TypeScript | `workers/guard-api/src/index.ts` | Deployed web UI |

**Drift risk.** Scenario catalogs, Tempest rows, goss simulation, and the six-step rail are copied across Python, Flask, and TypeScript. Contract tests check OpenAPI paths against Flask and Worker routes. They do not execute Worker behavior and they do not compare TypeScript lifecycle output to Python. A scenario string or Tempest note can drift until someone aligns the copies.

## Six-step rail

1. `tempest-api` — mock catalog evaluation, or skip on Docker live and GCP live
2. `create-dbaas` — create the instance (`PENDING` → `PROVISIONING`)
3. `wait-stable` — poll until `STABLE` or `FAIL_TO_CREATE` / `FAIL_TO_CONNECT`
4. `find-vm` — match the IaaS VM by DBaaS id or floating IP
5. `goss-validate` — guest checks (`Failed: 0`)
6. `cleanup` — delete the instance and VM; Docker live also runs `compose down -v`; GCP live removes temp files and leaves the VM running

The UI reports Tempest lane status and goss lane status separately.

## Honesty labels

| Label | Meaning |
|-------|---------|
| `mock-simulated` | Tempest or goss result produced by the mock oracle |
| `simulated: true` | Payload flag on mock Tempest and mock goss results |
| `cloud: false` | Mock Tempest did not talk to OpenStack |
| `ssh: false` | Mock goss did not open SSH |
| Tempest `skipped` | Docker live or GCP live did not run Tempest |
| `quality.json` | Checked-in pytest inventory, not a live CI badge |

A mock Tempest result is labeled mock-simulated and is not a real Tempest cloud run. Mock goss is labeled mock-simulated and is not real goss over SSH.

## Layout

```text
src/guard/          CLI, lifecycle, adapters, mock Tempest/goss, Docker live, GCP live
src/mock_server/    Flask mock IaaS/DBaaS/Tempest API
live/               Docker stand-in (sshd VM + PostgreSQL + MySQL) and GCP bootstrap
specs/goss/         goss files executed on the VM in Docker live and GCP live
specs/tempest/      bounded Tempest catalog and config template
web/                Next.js mock QA bench
workers/guard-api/  Cloudflare Worker mock API
tests/              unit, integration, contracts, performance, security, live
docs/               architecture, stack, test strategy, scenarios, Tempest, OpenAPI
```

## Engine IDs

| ID | Legacy alias | Family |
|----|--------------|--------|
| postgres-public | 5633 | postgresql |
| postgres-private | 5715 | postgresql |
| mysql-public | 5719 | mysql |
| mysql-private | 5726 | mysql |
| mysql-ha | 8018 | mysql |

## Out of scope

- Executing the Tempest suite or talking to OpenStack from mock, web, or Worker
- SSH or the goss binary on the Worker or the public UI
- Reusing the mock DBaaS state machine for Docker live or GCP live
- Creating Cloud SQL, OCI resources, or cloud credentials
- Opening PostgreSQL on the GCP VM to the public internet
- A plugin marketplace or dynamic engine loader
- Treating `quality.json` as a live CI result

## Deployed endpoints

- Web: https://iaas-dbaas-guard.vercel.app
- Mock API: https://guard-api.janetheglory.workers.dev
