"""The typed values the bridge exchanges with a ProfitDLL client.

Prices and money are ``Decimal`` (rule 33); times are milliseconds since the
Unix epoch, UTC (rule 30). Conversion from the DLL's doubles and B3-local
dates happens only in ``conversions.py``.
"""

from dataclasses import dataclass
from decimal import Decimal
from enum import IntEnum, StrEnum


class Exchange(StrEnum):
    """The exchange code the DLL takes beside a ticker."""

    BOVESPA = "B"
    BMF = "F"


class Aggressor(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


class TradeType(IntEnum):
    """TTradeType of the DLL, as the community wrapper lists it (docs/design-rules.md §116)."""

    CROSS_TRADE = 1
    AGGRESSOR_BUYER = 2
    AGGRESSOR_SELLER = 3
    AUCTION = 4
    SURVEILLANCE = 5
    EXPIT = 6
    OPTION_EXERCISE = 7
    OVER_THE_COUNTER = 8
    DERIVATIVE_TERM = 9
    INDEX = 10
    BTC = 11
    ON_BEHALF = 12
    RLP = 13
    BBT = 14
    RFQ = 15
    MPT = 16
    TAC = 17
    TAA = 18
    UNKNOWN = 32
    UPDATE = 33
    MID = 34
    OFF_EXCHANGE = 35


@dataclass(frozen=True, slots=True)
class ProfitCredentials:
    """The licence's activation key and the Nelogica login. Never logged or returned."""

    activation_key: str
    user: str
    password: str

    def __repr__(self) -> str:
        return "ProfitCredentials(<redacted>)"


@dataclass(frozen=True, slots=True)
class Trade:
    symbol: str
    exchange: Exchange
    time_msc: int
    trade_number: int
    price: Decimal
    quantity: int
    volume: Decimal
    buy_agent: int
    sell_agent: int
    trade_type: str
    """A ``TradeType`` name, or ``CODE_<n>`` for a code the list does not name."""
    aggressor: Aggressor | None
    edit: bool
    """The DLL flagged the record TC_IS_EDIT; its meaning is not yet checked on a real DLL."""


@dataclass(frozen=True, slots=True)
class ConnectionStatus:
    """The last result the DLL reported for each of its connections, by name.

    ``None`` until the DLL reports that connection for the first time.
    """

    login: str | None
    activation: str | None
    market_data: str | None

    @property
    def market_data_ready(self) -> bool:
        return (
            self.login == "CONNECTED"
            and self.activation == "VALID"
            and self.market_data == "CONNECTED"
        )
