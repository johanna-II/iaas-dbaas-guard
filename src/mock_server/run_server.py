"""Standalone mock server entrypoint."""

from __future__ import annotations

import os
import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mock_server.app import app  # noqa: E402


def _stop(signum: int, _frame: object) -> None:
    print(f"\nReceived signal {signum}, shutting down.")
    sys.exit(0)


def main() -> None:
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    port = int(os.environ.get("MOCK_SERVER_PORT", "5000"))
    print(f"Starting iaas-dbaas-guard mock API on port {port}...")
    host = os.environ.get("MOCK_SERVER_HOST", "127.0.0.1")
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    main()
