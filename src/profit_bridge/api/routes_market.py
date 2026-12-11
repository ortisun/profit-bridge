"""Health and the history of trades.

The routes are plain ``def``: a history request blocks until the DLL ends it,
so FastAPI runs them on its thread pool.
"""

from typing import TYPE_CHECKING, Annotated, cast

from fastapi import APIRouter, Query, Request

from profit_bridge.api.errors import query_error
from profit_bridge.api.schemas import HealthResponse, TradeOut, TradesPage
from profit_bridge.core.history_paging import PageOutOfRange, page_window, total_pages
from profit_bridge.profit.models import Exchange

if TYPE_CHECKING:
    from profit_bridge.api.app import BridgeState

router = APIRouter(prefix="/v1")


def _state(request: Request) -> BridgeState:
    return cast("BridgeState", request.app.state.bridge)


@router.get("/health", response_model=HealthResponse)
def get_health(request: Request) -> HealthResponse:
    state = _state(request)
    connection = state.client.connection()
    ready = connection.market_data_ready
    return HealthResponse(
        status="ok" if ready else "degraded",
        backend=state.backend,
        market_data_connected=ready,
        login=connection.login,
        activation=connection.activation,
        market_data=connection.market_data,
    )


@router.get("/trades", response_model=TradesPage)
def get_trades(
    request: Request,
    symbol: Annotated[str, Query(min_length=1)],
    exchange: Exchange,
    from_time_msc: Annotated[int, Query(ge=0)],
    to_time_msc: Annotated[int, Query(ge=1)],
    page: Annotated[int, Query(ge=1)] = 1,
) -> TradesPage:
    if to_time_msc <= from_time_msc:
        raise query_error("to_time_msc", "to_time_msc must be later than from_time_msc")
    state = _state(request)
    window_msc = state.history_window_seconds * 1000
    try:
        window = page_window(from_time_msc, to_time_msc, window_msc, page)
    except PageOutOfRange as error:
        raise query_error("page", str(error)) from error
    pages = total_pages(from_time_msc, to_time_msc, window_msc)
    trades = state.client.history_trades(symbol, exchange, window.from_time_msc, window.to_time_msc)
    return TradesPage(
        symbol=symbol,
        exchange=exchange,
        from_time_msc=from_time_msc,
        to_time_msc=to_time_msc,
        page=page,
        total_pages=pages,
        next_page=page + 1 if page < pages else None,
        trades=[TradeOut.of(trade) for trade in trades],
    )
