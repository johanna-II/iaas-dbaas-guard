# iaas-dbaas-guard

Harness that provisions a DBaaS instance, waits until it is STABLE, finds the dependent IaaS VM, then validates the dependency with the **goss** server-validation tool.

**Names:** `dbaas` is the database service. `goss` is [goss-org/goss](https://github.com/goss-org/goss), the validation tool.

## First release

| Mode | What runs |
|------|-----------|
| `--mode mock` (default) | In-process IaaS/DBaaS state machine. No cloud, no SSH. |
| `--mode live --target docker` | Local stand-in: sshd VM + PostgreSQL/MySQL, real goss over SSH, always cleaned up. |
| OCI | Deferred. This release creates no cloud account or resource. |

The Docker path is a stand-in, not a cloud IaaS API.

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

Expected last lines:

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
```

## Tests

```bash
python -m pytest tests/unit tests/integration tests/contracts tests/security --mode mock
```

## Docker live

Requires a running Docker engine. On Windows this means Docker Desktop with the WSL2/Hyper-V backend.

```bash
python -m guard run --mode live --target docker --engine postgres-public
python -m guard run --mode live --target docker --engine mysql-public
```

Compose always runs `down -v` in `finally`.

## Web

```bash
cd web
npm install
npm run dev
```

The deployed UI talks to the mock Worker only.

## Docs

- [ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [SCENARIOS.md](docs/SCENARIOS.md)
- [OpenAPI](docs/openapi/guard-api.yaml)
