"""``ProfitClient`` over the real ProfitDLL (Windows only, a licensed activation key).

The DLL answers a history request asynchronously, on its own thread: trades
arrive through the history-trade callback and the end through the progress
callback (100) or a trade flagged ``TC_LAST_PACKET``. Callbacks only copy
data and set events; they never call back into the DLL, except
``TranslateTrade``, which must run inside the callback.

Not yet run against a real DLL (docs/design-rules.md §116).
"""

import ctypes
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field

from profit_bridge.profit import abi
from profit_bridge.profit.conversions import (
    aggressor_of,
    b3_local_to_time_msc,
    connection_status,
    decimal_of,
    history_request_texts,
    trade_type_name,
)
from profit_bridge.profit.errors import (
    NL_OK,
    HistoryTimeout,
    MarketDataUnavailable,
    ProfitError,
    UnknownSymbol,
    error_of,
)
from profit_bridge.profit.models import ConnectionStatus, Exchange, ProfitCredentials, Trade

_log = logging.getLogger(__name__)


@dataclass
class _HistoryRequest:
    symbol: str
    exchange: Exchange
    trades: list[Trade] = field(default_factory=list[Trade])
    done: threading.Event = field(default_factory=threading.Event)
    unknown_symbol: bool = False
    untranslated: int = 0
    last_failure_code: int | None = None

    def matches(self, ticker: str | None, exchange: str | None) -> bool:
        return (ticker or "").upper() == self.symbol.upper() and (
            exchange is None or exchange == self.exchange.value
        )


class RealProfitClient:
    def __init__(
        self,
        dll_path: str,
        *,
        history_timeout_seconds: float,
        load: Callable[[str], ctypes.CDLL] = abi.load,
    ) -> None:
        self._dll_path = dll_path
        self._load = load
        self._history_timeout_seconds = history_timeout_seconds
        self._library: ctypes.CDLL | None = None
        self._results: dict[int, int] = {}
        self._request_lock = threading.Lock()
        # The request the callbacks feed. After a timeout it stays set, so its late
        # trades drain into it instead of into the next request of the same symbol.
        self._open: _HistoryRequest | None = None
        self._callbacks = (
            abi.StateCallback(self._on_state),
            abi.DailyCallback(_ignore_daily),
            abi.ProgressCallback(self._on_progress),
            abi.TradeCallbackV2(self._on_history_trade),
            abi.InvalidTickerCallback(self._on_invalid_ticker),
        )

    def connect(self, credentials: ProfitCredentials) -> None:
        library = self._load(self._dll_path)
        state, daily, progress, history_trade, invalid_ticker = self._callbacks
        code = int(
            library.DLLInitializeMarketLogin(
                credentials.activation_key,
                credentials.user,
                credentials.password,
                state,
                None,
                daily,
                None,
                None,
                None,
                progress,
                None,
            )
        )
        if code != NL_OK:
            raise error_of(code, f"DLLInitializeMarketLogin returned {code:#x}")
        for name, callback in (
            ("SetHistoryTradeCallbackV2", history_trade),
            ("SetInvalidTickerCallback", invalid_ticker),
        ):
            code = int(getattr(library, name)(callback))
            if code != NL_OK:
                raise error_of(code, f"{name} returned {code:#x}")
        self._library = library

    def disconnect(self) -> None:
        if self._library is not None:
            self._library.DLLFinalize()
            self._library = None

    def connection(self) -> ConnectionStatus:
        return connection_status(dict(self._results))

    def history_trades(
        self, symbol: str, exchange: Exchange, from_time_msc: int, to_time_msc: int
    ) -> list[Trade]:
        library = self._library
        status = self.connection()
        if library is None or not status.market_data_ready:
            raise MarketDataUnavailable(f"market data is not connected: {status}")
        start, end = history_request_texts(from_time_msc, to_time_msc)
        with self._request_lock:
            previous = self._open
            if previous is not None and not previous.done.wait(self._history_timeout_seconds):
                raise HistoryTimeout(
                    f"the earlier request for {previous.symbol} has still not ended"
                )
            request = _HistoryRequest(symbol, exchange)
            self._open = request
            code = int(library.GetHistoryTrades(symbol, exchange.value, start, end))
            if code != NL_OK:
                self._open = None
                raise error_of(code, f"GetHistoryTrades({symbol}, {start}, {end}) refused")
            if not request.done.wait(self._history_timeout_seconds):
                raise HistoryTimeout(
                    f"GetHistoryTrades({symbol}, {start}, {end}) did not end in "
                    f"{self._history_timeout_seconds} s"
                )
            self._open = None
        if request.unknown_symbol:
            raise UnknownSymbol(f"{symbol} is not a symbol of exchange {exchange.value}")
        if request.untranslated:
            raise ProfitError(
                f"{request.untranslated} trades of {symbol} could not be translated",
                nl_code=request.last_failure_code,
            )
        inside = [t for t in request.trades if from_time_msc <= t.time_msc < to_time_msc]
        return sorted(inside, key=lambda t: (t.time_msc, t.trade_number))

    def _on_state(self, state: int, result: int) -> None:
        self._results[state] = result

    def _on_progress(self, asset: abi.TAssetID, progress: int) -> None:
        request = self._open
        if request is not None and progress >= 100 and request.matches(asset.ticker, asset.bolsa):
            request.done.set()

    def _on_history_trade(
        self, asset: abi.TConnectorAssetIdentifier, trade_handle: int, flags: int
    ) -> None:
        request = self._open
        if request is None or not request.matches(asset.Ticker, asset.Exchange):
            return
        try:
            raw = abi.TConnectorTrade()
            raw.Version = 0
            library = self._library
            code = (
                int(library.TranslateTrade(ctypes.c_size_t(trade_handle), ctypes.pointer(raw)))
                if library is not None
                else None
            )
            if code != NL_OK:
                request.untranslated += 1
                request.last_failure_code = code
            else:
                request.trades.append(_trade(request, raw, edit=bool(flags & abi.TC_IS_EDIT)))
        except Exception:
            # An exception must not cross into the DLL's thread; the request fails instead.
            _log.exception("history trade callback failed")
            request.untranslated += 1
        if flags & abi.TC_LAST_PACKET:
            request.done.set()

    def _on_invalid_ticker(
        self,
        # The pointer type ctypes passes has no public name.
        asset: ctypes._Pointer[abi.TConnectorAssetIdentifier],  # pyright: ignore[reportPrivateUsage]
    ) -> None:
        identifier = asset.contents
        request = self._open
        if request is not None and request.matches(identifier.Ticker, identifier.Exchange):
            request.unknown_symbol = True
            request.done.set()


def _trade(request: _HistoryRequest, raw: abi.TConnectorTrade, *, edit: bool) -> Trade:
    date = raw.TradeDate
    return Trade(
        symbol=request.symbol,
        exchange=request.exchange,
        time_msc=b3_local_to_time_msc(
            date.wYear,
            date.wMonth,
            date.wDay,
            date.wHour,
            date.wMinute,
            date.wSecond,
            date.wMilliseconds,
        ),
        trade_number=raw.TradeNumber,
        price=decimal_of(raw.Price),
        quantity=raw.Quantity,
        volume=decimal_of(raw.Volume),
        buy_agent=raw.BuyAgent,
        sell_agent=raw.SellAgent,
        trade_type=trade_type_name(raw.TradeType),
        aggressor=aggressor_of(raw.TradeType),
        edit=edit,
    )


def _ignore_daily(*_: object) -> None:
    """The wrapper passes a daily callback to the login; the bridge reads no daily candles."""
