"""Command-line interface for iaas-dbaas-guard."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from guard.engines import ENGINES, SCENARIOS
from guard.exceptions import ConfigError
from guard.lifecycle import run_cycle
from guard.models import RunRequest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="guard",
        description=(
            "QA platform: Tempest API/control-plane checks, then goss guest "
            "validation of the DBaaS dependency."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Run one lifecycle cycle")
    run.add_argument("--mode", choices=("mock", "live"), default="mock")
    run.add_argument("--target", choices=("docker", "gcp", "oci"), default=None)
    run.add_argument("--engine", default="postgres-public")
    run.add_argument("--region", default="kr")
    run.add_argument("--flavor", default="db.small")
    run.add_argument("--network-type", choices=("PUBLIC", "PRIVATE"), default=None)
    run.add_argument("--scenario", choices=SCENARIOS, default="ok")
    run.add_argument("--timeout", type=float, default=30.0)
    run.add_argument("--base-url", default=None, help="Mock API base URL; omit for in-process mock")
    run.add_argument("--json", action="store_true")

    sub.add_parser("engines", help="List DBaaS engine cases")
    sub.add_parser("scenarios", help="List mock scenarios")
    sub.add_parser("tempest-preflight", help="Report live Tempest readiness without creating resources")
    serve = sub.add_parser("serve-mock", help="Start the Flask mock API")
    serve.add_argument("--port", type=int, default=5000)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "engines":
        for engine in ENGINES:
            print(f"{engine.engine_id}\talias={engine.alias}\t{engine.family}\t{engine.network_type}")
        return 0
    if args.command == "scenarios":
        for scenario in SCENARIOS:
            print(scenario)
        return 0
    if args.command == "tempest-preflight":
        from guard.tempest_live import tempest_preflight

        payload = tempest_preflight()
        print(json.dumps(payload, indent=2))
        return 0 if payload.get("ready") else 1
    if args.command == "serve-mock":
        from mock_server.app import app

        app.run(host="127.0.0.1", port=args.port, debug=False)
        return 0

    request = RunRequest(
        engine=args.engine,
        region=args.region,
        flavor=args.flavor,
        network_type=args.network_type,
        scenario=args.scenario,
        mode=args.mode,
        target=args.target if args.mode == "live" else None,
        timeout_s=args.timeout,
        poll_interval_s=0.05,
    )
    try:
        result = run_cycle(request, base_url=args.base_url)
    except ConfigError as exc:
        print(f"CONFIG ERROR: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(f"mode={result.mode} engine={result.engine} scenario={result.scenario}")
        tempest_lane = (result.lanes or {}).get("tempest") or {}
        goss_lane = (result.lanes or {}).get("goss") or {}
        print(
            f"tempest lane={tempest_lane.get('status', 'n/a')} "
            f"mode={result.tempest_mode or 'n/a'} simulated={result.tempest_simulated}"
        )
        print(
            f"goss lane={goss_lane.get('status', 'n/a')} "
            f"mode={result.goss_mode or 'n/a'} simulated={result.goss_simulated}"
        )
        if result.tempest_note:
            print(result.tempest_note)
        for step in result.steps:
            print(f"  [{step.status}] {step.name}: {step.detail}")
        if result.goss_output:
            print(result.goss_output.rstrip())
        if result.ok:
            print("RESULT: PASS  Failed: 0")
        else:
            print(f"RESULT: FAIL  {result.error}")
        print(f"cleanup={'ok' if result.cleaned_up else 'failed'}")
    if result.ok:
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
