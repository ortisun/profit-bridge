"""``ProfitClient``: the one contract the bridge uses to speak to ProfitDLL.

Every other module depends on this ``Protocol``. ``fake_client.FakeProfitClient``
satisfies it deterministically for every test; ``real_client.RealProfitClient``
(Windows only) satisfies it by calling the DLL.
"""

from typing import Protocol

from profit_bridge.profit.models import ConnectionStatus, Exchange, ProfitCredentials, Trade


class ProfitClient(Protocol):
    def connect(self, credentials: ProfitCredentials) -> None:
        """Start the DLL's market-data session; returns before the connections are up."""
        ...

    def disconnect(self) -> None: ...

    def connection(self) -> ConnectionStatus: ...

    def history_trades(
        self, symbol: str, exchange: Exchange, from_time_msc: int, to_time_msc: int
    ) -> list[Trade]:
        """Every trade with ``from_time_msc <= time_msc < to_time_msc``, oldest first.

        Raises ``MarketDataUnavailable``, ``UnknownSymbol``, ``HistoryPeriodLimit``
        or ``HistoryTimeout``.
        """
        ...
