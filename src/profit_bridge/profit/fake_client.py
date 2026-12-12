"""A deterministic ProfitDLL for tests and local runs: no Windows, network or licence.

It knows three symbols and prints one trade every ``SPACING_MS`` at the
multiples of that spacing, so the trades of any range can be computed by hand.
Like the server, it refuses a range that starts more than ``HISTORY_DAYS``
before its clock.
"""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from profit_bridge.profit.conversions import aggressor_of, trade_type_name
from profit_bridge.profit.errors import (
    NL_HISTORY_PERIOD_LIMIT,
    HistoryPeriodLimit,
    MarketDataUnavailable,
    UnknownSymbol,
)
from profit_bridge.profit.models import (
    ConnectionStatus,
    Exchange,
    ProfitCredentials,
    Trade,
    TradeType,
)

SPACING_MS = 250
HISTORY_DAYS = 30
_DAY_MS = 86_400_000
# Cycled by the trade's sequence number: a buyer aggression, a seller aggression, a cross.
_TRADE_TYPES = (TradeType.AGGRESSOR_BUYER, TradeType.AGGRESSOR_SELLER, TradeType.CROSS_TRADE)


@dataclass(frozen=True, slots=True)
class FakeSymbol:
    exchange: Exchange
    base_price: Decimal
    tick_size: Decimal


FAKE_SYMBOLS: dict[str, FakeSymbol] = {
    "WINZ26": FakeSymbol(Exchange.BMF, Decimal("130000"), Decimal("5")),
    "WDOZ26": FakeSymbol(Exchange.BMF, Decimal("5400.0"), Decimal("0.5")),
    "PETR4": FakeSymbol(Exchange.BOVESPA, Decimal("38.50"), Decimal("0.01")),
}

DISCONNECTED = ConnectionStatus(login=None, activation=None, market_data=None)
CONNECTED = ConnectionStatus(login="CONNECTED", activation="VALID", market_data="CONNECTED")


class FakeProfitClient:
    def __init__(self, now_msc: Callable[[], int]) -> None:
        self._now_msc = now_msc
        self._status = DISCONNECTED

    def connect(self, credentials: ProfitCredentials) -> None:
        del credentials
        self._status = CONNECTED

    def disconnect(self) -> None:
        self._status = DISCONNECTED

    def connection(self) -> ConnectionStatus:
        return self._status

    def set_connection(self, status: ConnectionStatus) -> None:
        """Put the fake in a state the DLL can report, such as a dropped market-data link."""
        self._status = status

    def history_trades(
        self, symbol: str, exchange: Exchange, from_time_msc: int, to_time_msc: int
    ) -> list[Trade]:
        if not self._status.market_data_ready:
            raise MarketDataUnavailable(f"market data is not connected: {self._status}")
        known = FAKE_SYMBOLS.get(symbol)
        if known is None or known.exchange is not exchange:
            raise UnknownSymbol(f"{symbol} is not a symbol of exchange {exchange.value}")
        if from_time_msc < self._now_msc() - HISTORY_DAYS * _DAY_MS:
            raise HistoryPeriodLimit(
                f"the server keeps {HISTORY_DAYS} days of trades",
                nl_code=NL_HISTORY_PERIOD_LIMIT,
            )
        first = -(-from_time_msc // SPACING_MS)
        last = -(-to_time_msc // SPACING_MS)
        return [_trade(symbol, known, number) for number in range(first, last)]


def _trade(symbol: str, known: FakeSymbol, number: int) -> Trade:
    price = known.base_price + known.tick_size * ((number % 7) - 3)
    quantity = 1 + number % 5
    trade_type = _TRADE_TYPES[number % len(_TRADE_TYPES)]
    return Trade(
        symbol=symbol,
        exchange=known.exchange,
        time_msc=number * SPACING_MS,
        trade_number=number,
        price=price,
        quantity=quantity,
        volume=price * quantity,
        buy_agent=100 + number % 4,
        sell_agent=200 + number % 3,
        trade_type=trade_type_name(trade_type),
        aggressor=aggressor_of(trade_type),
        edit=False,
    )
