# Architecture

## Purpose

The harness creates a DBaaS instance, waits for STABLE, locates the IaaS VM that uses that database, connects over SSH, and runs goss.

## Layout

```text
src/guard/          client, lifecycle, CLI, Docker live adapter
src/mock_server/    Flask mock IaaS/DBaaS API
live/               Docker stand-in (sshd VM + PostgreSQL + MySQL)
specs/goss/         goss files executed on the VM
web/                Next.js mock bench
workers/guard-api/  Cloudflare Worker mock API
tests/              unit, integration, contracts, performance, security, live
```

## Lifecycle

1. Create a DBaaS instance (`PENDING` → `PROVISIONING`).
2. Poll metadata until `STABLE` or `FAIL_TO_CREATE` / `FAIL_TO_CONNECT`.
3. Find the IaaS VM by DBaaS id or floating IP.
4. Validate with goss (`Failed: 0`).
5. Delete the instance and VM. Docker live also runs `compose down -v`.

Mock and live share `run_cycle()`. Mock uses the in-process store or the HTTP mock API. Live uses Docker only in this release.

## Why the web is mock-only

Cloudflare Workers cannot host SSH, a goss process, or long provisioning waits (CPU limit, no processes). The public UI therefore runs mock scenarios. Docker live is documented for the CLI and the manual GitHub Actions workflow.

## Engine IDs

| ID | Legacy alias | Family |
|----|--------------|--------|
| postgres-public | 5633 | postgresql |
| postgres-private | 5715 | postgresql |
| mysql-public | 5719 | mysql |
| mysql-private | 5726 | mysql |
| mysql-ha | 8018 | mysql |

## Deferred

OCI Always Free live, janitor, and cloud credentials are out of scope for this release.

## Deployed endpoints

- Web: https://iaas-dbaas-guard.vercel.app
- Mock API: https://guard-api.janetheglory.workers.dev
