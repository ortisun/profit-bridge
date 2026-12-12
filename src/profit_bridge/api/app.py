"""The FastAPI application factory. Every dependency is injected, so each test builds its own app."""

from dataclasses import dataclass
from typing import Literal

from fastapi import FastAPI

from profit_bridge.api.errors import install_error_handlers
from profit_bridge.api.routes_market import router as market_router
from profit_bridge.profit.client import ProfitClient


@dataclass(frozen=True, slots=True)
class BridgeState:
    client: ProfitClient
    backend: Literal["fake", "real"]
    history_window_seconds: int


def create_app(state: BridgeState) -> FastAPI:
    app = FastAPI(title="profit-bridge", version="0.1.0")
    app.state.bridge = state
    install_error_handlers(app)
    app.include_router(market_router)
    return app
