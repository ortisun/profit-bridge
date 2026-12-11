"""An app over the fake DLL, with a fixed clock and a window the tests can count by hand."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from profit_bridge.api.app import BridgeState, create_app
from profit_bridge.profit.fake_client import FakeProfitClient
from profit_bridge.profit.models import ProfitCredentials

# 2026-12-10 13:00:00 UTC, 10:00 in São Paulo.
NOW_MSC = 1_796_907_600_000
WINDOW_SECONDS = 60


def build_test_app(*, connected: bool = True) -> tuple[FastAPI, FakeProfitClient]:
    fake = FakeProfitClient(now_msc=lambda: NOW_MSC)
    if connected:
        fake.connect(ProfitCredentials(activation_key="k", user="u", password="p"))
    app = create_app(
        BridgeState(client=fake, backend="fake", history_window_seconds=WINDOW_SECONDS)
    )
    return app, fake


def http_client(app: FastAPI) -> TestClient:
    return TestClient(app)
