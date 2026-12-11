"""The real client's request cycle, over a stub of the DLL that calls back like the wrapper says.

The stub calls the client's callbacks on the test's thread or on a timer thread.
The ABI itself (layouts, stdcall) is only checked against a real DLL.
"""

import ctypes
import threading
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, cast

import pytest

from profit_bridge.profit import abi
from profit_bridge.profit.errors import (
    NL_HISTORY_PERIOD_LIMIT,
    NL_INTERNAL_ERROR,
    NL_OK,
    HistoryPeriodLimit,
    HistoryTimeout,
    MarketDataUnavailable,
    ProfitError,
    UnknownSymbol,
)
from profit_bridge.profit.models import Exchange, ProfitCredentials
from profit_bridge.profit.real_client import RealProfitClient

# 2026-12-10 10:00:00.000 in São Paulo.
TEN_AM_MSC = 1_796_907_600_000
MINUTE_MSC = 60_000
CREDENTIALS = ProfitCredentials(activation_key="k", user="u", password="p")


@dataclass(frozen=True)
class LocalTrade:
    """A trade as the DLL would translate it: B3 local time on 2026-12-10."""

    hour: int
    minute: int
    second: int
    millisecond: int
    number: int
    price: float = 130_000.0


class StubLibrary:
    def __init__(self) -> None:
        self.state: Any = None
        self.progress: Any = None
        self.history_trade: Any = None
        self.invalid_ticker: Any = None
        self.trades: dict[int, LocalTrade] = {}
        self.untranslatable: set[int] = set()
        self.requests: list[tuple[str, str, str, str]] = []
        self.on_request: Callable[[], int] = lambda: NL_OK
        self.report_connected = True

    def DLLInitializeMarketLogin(self, *args: Any) -> int:
        self.state, self.progress = args[3], args[9]
        if self.report_connected:
            for state, result in ((0, 0), (3, 0), (2, 4)):
                self.state(state, result)
        return NL_OK

    def SetHistoryTradeCallbackV2(self, callback: Any) -> int:
        self.history_trade = callback
        return NL_OK

    def SetInvalidTickerCallback(self, callback: Any) -> int:
        self.invalid_ticker = callback
        return NL_OK

    def GetHistoryTrades(self, ticker: str, exchange: str, start: str, end: str) -> int:
        self.requests.append((ticker, exchange, start, end))
        return self.on_request()

    def TranslateTrade(self, handle: ctypes.c_size_t, target: Any) -> int:
        if handle.value in self.untranslatable:
            return NL_INTERNAL_ERROR
        trade = self.trades[handle.value]
        raw = target.contents
        raw.TradeDate = abi.SystemTime(
            2026, 12, 4, 10, trade.hour, trade.minute, trade.second, trade.millisecond
        )
        raw.TradeNumber = trade.number
        raw.Price = trade.price
        raw.Quantity = 1
        raw.Volume = trade.price
        raw.BuyAgent = 3
        raw.SellAgent = 72
        raw.TradeType = 2
        return NL_OK

    def DLLFinalize(self) -> int:
        return NL_OK

    def deliver(self, ticker: str, trades: list[LocalTrade], *, last_packet: bool = False) -> None:
        asset = abi.TConnectorAssetIdentifier(0, ticker, "F", 0)
        for index, trade in enumerate(trades):
            self.trades[trade.number] = trade
            final = last_packet and index == len(trades) - 1
            self.history_trade(asset, trade.number, abi.TC_LAST_PACKET if final else 0)

    def finish(self, ticker: str) -> None:
        self.progress(abi.TAssetID(ticker, "F", 0), 100)


def connected(stub: StubLibrary, *, timeout: float = 1.0) -> RealProfitClient:
    client = RealProfitClient(
        "ProfitDLL64.dll",
        history_timeout_seconds=timeout,
        load=lambda _path: cast(ctypes.CDLL, stub),
    )
    client.connect(CREDENTIALS)
    return client


def read_minute(client: RealProfitClient, symbol: str = "WINZ26") -> list[int]:
    trades = client.history_trades(symbol, Exchange.BMF, TEN_AM_MSC, TEN_AM_MSC + MINUTE_MSC)
    return [trade.trade_number for trade in trades]


def test_only_the_trades_inside_the_range_come_back_oldest_first() -> None:
    stub = StubLibrary()
    stub.on_request = lambda: (
        stub.deliver(
            "WINZ26",
            [
                LocalTrade(10, 1, 0, 0, number=4),
                LocalTrade(10, 0, 59, 999, number=3),
                LocalTrade(10, 0, 0, 0, number=2),
                LocalTrade(9, 59, 59, 999, number=1),
            ],
        ),
        stub.finish("WINZ26"),
        NL_OK,
    )[-1]

    assert read_minute(connected(stub)) == [2, 3]


def test_a_translated_trade_carries_utc_time_decimals_and_the_aggressor() -> None:
    stub = StubLibrary()
    stub.on_request = lambda: (
        stub.deliver("WINZ26", [LocalTrade(10, 0, 0, 250, number=7, price=130_005.0)]),
        stub.finish("WINZ26"),
        NL_OK,
    )[-1]

    (trade,) = connected(stub).history_trades(
        "WINZ26", Exchange.BMF, TEN_AM_MSC, TEN_AM_MSC + MINUTE_MSC
    )

    assert (trade.time_msc, trade.price, trade.aggressor, trade.sell_agent) == (
        TEN_AM_MSC + 250,
        Decimal("130005.0"),
        "BUY",
        72,
    )


def test_a_trade_flagged_as_the_last_packet_ends_the_request() -> None:
    stub = StubLibrary()
    stub.on_request = lambda: (
        stub.deliver("WINZ26", [LocalTrade(10, 0, 1, 0, number=5)], last_packet=True),
        NL_OK,
    )[-1]

    assert read_minute(connected(stub)) == [5]


def test_trades_of_another_symbol_are_not_mixed_in() -> None:
    stub = StubLibrary()
    stub.on_request = lambda: (
        stub.deliver("WDOZ26", [LocalTrade(10, 0, 1, 0, number=8)]),
        stub.finish("WDOZ26"),
        stub.finish("WINZ26"),
        NL_OK,
    )[-1]

    assert read_minute(connected(stub)) == []


def test_late_trades_of_a_timed_out_request_drain_into_it_and_not_into_the_next() -> None:
    stub = StubLibrary()
    client = connected(stub, timeout=0.2)
    with pytest.raises(HistoryTimeout):
        read_minute(client)
    late = threading.Timer(
        0.02,
        lambda: (
            stub.deliver("WINZ26", [LocalTrade(10, 0, 2, 0, number=1)]),
            stub.finish("WINZ26"),
        ),
    )
    stub.on_request = lambda: (
        stub.deliver("WINZ26", [LocalTrade(10, 0, 3, 0, number=2)]),
        stub.finish("WINZ26"),
        NL_OK,
    )[-1]

    late.start()
    second = read_minute(client)
    late.join()

    assert second == [2]
    assert len(stub.requests) == 2


def test_a_request_that_never_ended_blocks_the_next_without_asking_the_dll() -> None:
    stub = StubLibrary()
    client = connected(stub, timeout=0.05)
    with pytest.raises(HistoryTimeout):
        read_minute(client)

    with pytest.raises(HistoryTimeout, match="earlier request"):
        read_minute(client)

    assert len(stub.requests) == 1


def test_an_invalid_ticker_reported_by_callback_is_an_unknown_symbol() -> None:
    stub = StubLibrary()
    asset = abi.TConnectorAssetIdentifier(0, "XXXX11", "F", 0)
    stub.on_request = lambda: (stub.invalid_ticker(ctypes.pointer(asset)), NL_OK)[-1]

    with pytest.raises(UnknownSymbol):
        read_minute(connected(stub), symbol="XXXX11")


def test_a_refused_request_raises_its_failure_and_frees_the_next() -> None:
    stub = StubLibrary()
    client = connected(stub)
    stub.on_request = lambda: NL_HISTORY_PERIOD_LIMIT
    with pytest.raises(HistoryPeriodLimit):
        read_minute(client)
    stub.on_request = lambda: (stub.finish("WINZ26"), NL_OK)[-1]

    assert read_minute(client) == []


def test_a_trade_the_dll_cannot_translate_fails_the_whole_request() -> None:
    stub = StubLibrary()
    stub.untranslatable.add(9)
    stub.on_request = lambda: (
        stub.deliver("WINZ26", [LocalTrade(10, 0, 1, 0, number=9)]),
        stub.finish("WINZ26"),
        NL_OK,
    )[-1]

    with pytest.raises(ProfitError, match="1 trades") as failed:
        read_minute(connected(stub))

    assert failed.value.nl_code == NL_INTERNAL_ERROR


def test_nothing_is_asked_before_market_data_is_up() -> None:
    stub = StubLibrary()
    stub.report_connected = False

    with pytest.raises(MarketDataUnavailable):
        read_minute(connected(stub))

    assert stub.requests == []
