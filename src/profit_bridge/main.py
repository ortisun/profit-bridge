"""Composition root: reads the environment, wires the client and the app, serves.

Run with ``python -m profit_bridge.main``. ``PROFIT_BRIDGE_CLIENT_BACKEND``
selects ``fake`` (the default; demo data, any platform) or ``real`` (Windows,
the DLL at ``PROFIT_BRIDGE_DLL_PATH`` and the three credential variables).
"""

import logging
import os
import sys
import time
from collections.abc import Mapping

import uvicorn

from profit_bridge.api.app import BridgeState, create_app
from profit_bridge.profit.client import ProfitClient
from profit_bridge.profit.fake_client import FakeProfitClient
from profit_bridge.profit.models import ProfitCredentials
from profit_bridge.secrets import read_credentials
from profit_bridge.settings import BridgeSettings

_log = logging.getLogger("profit_bridge")


def build_client(
    settings: BridgeSettings, env: Mapping[str, str]
) -> tuple[ProfitClient, ProfitCredentials]:
    if settings.backend == "fake":
        fake = FakeProfitClient(now_msc=lambda: time.time_ns() // 1_000_000)
        return fake, ProfitCredentials(activation_key="fake", user="fake", password="fake")
    from profit_bridge.profit.real_client import RealProfitClient

    real = RealProfitClient(
        settings.dll_path, history_timeout_seconds=settings.history_timeout_seconds
    )
    return real, read_credentials(env)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    env = os.environ
    settings = BridgeSettings.from_env(env)
    client, credentials = build_client(settings, env)
    client.connect(credentials)
    _log.info("profit-bridge %s backend on %s:%s", settings.backend, settings.host, settings.port)
    app = create_app(
        BridgeState(
            client=client,
            backend=settings.backend,
            history_window_seconds=settings.history_window_seconds,
        )
    )
    try:
        uvicorn.run(app, host=settings.host, port=settings.port, log_config=None)
    finally:
        client.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(main())
