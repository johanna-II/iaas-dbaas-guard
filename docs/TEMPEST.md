# Tempest lane

Tempest tests OpenStack / IaaS APIs and the control plane. goss validates the guest VM after the DBaaS instance and dependent VM exist.

One platform cycle is:

1. Tempest API checks
2. DBaaS create, wait for STABLE, find the VM
3. goss guest checks
4. Cleanup

The UI reports Tempest lane status and goss lane status separately.

## Mock (default)

`--mode mock`, the Flask mock, the Worker, and the web UI load a bounded catalog in `specs/tempest/catalog.yaml`.

A mock Tempest result is labeled `mock-simulated`. It is not a real Tempest cloud run. The mock does not execute the Tempest suite and does not talk to OpenStack.

The mock oracle keys off the scenario. Every catalog row passes unless the scenario is `tempest-fail`, which fails `identity.issue_token`. The simulator does not call `POST /api/identity/tokens` or the other paths listed below. Those paths exist as standalone mock endpoints and as catalog metadata.

Config template: `specs/tempest/tempest.conf`. Credentials never belong in that file.

## Live path

Full Tempest needs:

- a `tempest` binary
- a reachable OpenStack cloud the operator already has
- `OS_AUTH_URL`, `OS_USERNAME`, `OS_PROJECT_NAME`, and the matching secret variables in the environment

```text
python -m guard tempest-preflight
```

Preflight reports readiness only. It does not start Tempest and does not create resources.

If this machine has no OpenStack cloud, keep using mock. Docker live is a goss stand-in, not an OpenStack control plane, so the Tempest lane is skipped there. GCP live is an existing IaaS guest sample, so the Tempest lane is skipped there as well.

This repository does not create an OCI account or cloud resources. GCP live uses a VM the operator already created.

## Bounded catalog

These rows name the OpenStack-style APIs the catalog describes. Mock validation does not invoke them.

| ID | Catalog path |
|----|----------------|
| `identity.issue_token` | `POST /api/identity/tokens` |
| `compute.servers_list` | `GET /api/iaas/instances` |
| `network.api_available` | `GET /api/network` |
| `dbaas.engine_catalog` | `GET /api/engines` |
| `control.health` | `GET /health` |

Scenario `tempest-fail` fails `identity.issue_token`, skips goss, and still attempts cleanup.
