"""The one boundary between the DLL's values and the bridge's (rules 30 and 33).

The DLL speaks B3 local time as text ``dd/mm/yyyy HH:MM:SS`` and as SYSTEMTIME
fields, and prices as doubles. Nothing here imports ``ctypes``, so every
conversion is tested on any platform.
"""

from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from profit_bridge.profit.models import Aggressor, ConnectionStatus, TradeType

B3_TIME_ZONE = ZoneInfo("America/Sao_Paulo")
_DLL_DATE_FORMAT = "%d/%m/%Y %H:%M:%S"


def dll_date_text(time_msc: int) -> str:
    """The B3-local second that holds ``time_msc``, as ``GetHistoryTrades`` takes it."""
    moment = datetime.fromtimestamp(time_msc // 1000, UTC).astimezone(B3_TIME_ZONE)
    return moment.strftime(_DLL_DATE_FORMAT)


def history_request_texts(from_time_msc: int, to_time_msc: int) -> tuple[str, str]:
    """A start and an end that cover ``[from_time_msc, to_time_msc)`` whole.

    The DLL takes whole seconds and its end may be inclusive or exclusive, so the
    end is one second past the range; the caller keeps only the trades inside it.
    """
    end_second = -(-to_time_msc // 1000) + 1
    return dll_date_text(from_time_msc), dll_date_text(end_second * 1000)


def b3_local_to_time_msc(
    year: int, month: int, day: int, hour: int, minute: int, second: int, millisecond: int
) -> int:
    # Whole seconds first: a float timestamp times 1000 can land one millisecond short.
    local = datetime(year, month, day, hour, minute, second, tzinfo=B3_TIME_ZONE)
    return int(local.timestamp()) * 1000 + millisecond


def trade_type_name(code: int) -> str:
    try:
        return TradeType(code).name
    except ValueError:
        return f"CODE_{code}"


def aggressor_of(code: int) -> Aggressor | None:
    if code == TradeType.AGGRESSOR_BUYER:
        return Aggressor.BUY
    if code == TradeType.AGGRESSOR_SELLER:
        return Aggressor.SELL
    return None


def decimal_of(value: float) -> Decimal:
    """``Decimal(str(0.1))`` is ``Decimal('0.1')``; ``Decimal(0.1)`` is not."""
    return Decimal(str(value))


# TStateCallback(nConnStateType, nResult): the connection, then its result.
STATE_LOGIN = 0
STATE_MARKET_DATA = 2
STATE_ACTIVATION = 3

_LOGIN_RESULTS = {
    0: "CONNECTED",
    1: "INVALID",
    2: "INVALID_PASSWORD",
    3: "BLOCKED_PASSWORD",
    4: "EXPIRED_PASSWORD",
    200: "UNKNOWN_ERROR",
}
_MARKET_DATA_RESULTS = {
    0: "DISCONNECTED",
    1: "CONNECTING",
    2: "WAITING",
    3: "NOT_LOGGED",
    4: "CONNECTED",
    5: "PERFORMANCE_WARNING",
    6: "PARTIAL_CONNECTED",
}
_ACTIVATION_RESULTS = {0: "VALID", 1: "INVALID"}


def connection_status(results: Mapping[int, int]) -> ConnectionStatus:
    """The last result of each connection, from the last ``nResult`` per ``nConnStateType``."""

    def name(state: int, names: Mapping[int, str]) -> str | None:
        result = results.get(state)
        if result is None:
            return None
        return names.get(result, f"CODE_{result}")

    return ConnectionStatus(
        login=name(STATE_LOGIN, _LOGIN_RESULTS),
        activation=name(STATE_ACTIVATION, _ACTIVATION_RESULTS),
        market_data=name(STATE_MARKET_DATA, _MARKET_DATA_RESULTS),
    )
