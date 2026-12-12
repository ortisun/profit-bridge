"""Response models of the REST contract (``contracts/profit_bridge/openapi.yaml``).

Prices and money leave as decimal strings in fixed-point form, never as JSON
numbers or in exponent form (rule 33).
"""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, PlainSerializer

from profit_bridge.profit.models import Aggressor, Exchange, Trade

DecimalStr = Annotated[Decimal, PlainSerializer(lambda value: format(value, "f"))]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    backend: Literal["fake", "real"]
    market_data_connected: bool
    login: str | None
    activation: str | None
    market_data: str | None


class TradeOut(BaseModel):
    symbol: str
    exchange: Exchange
    time_msc: int
    trade_number: int
    price: DecimalStr
    quantity: int
    volume: DecimalStr
    buy_agent: int
    sell_agent: int
    trade_type: str
    aggressor: Aggressor | None
    edit: bool

    @classmethod
    def of(cls, trade: Trade) -> TradeOut:
        return cls(
            symbol=trade.symbol,
            exchange=trade.exchange,
            time_msc=trade.time_msc,
            trade_number=trade.trade_number,
            price=trade.price,
            quantity=trade.quantity,
            volume=trade.volume,
            buy_agent=trade.buy_agent,
            sell_agent=trade.sell_agent,
            trade_type=trade.trade_type,
            aggressor=trade.aggressor,
            edit=trade.edit,
        )


class TradesPage(BaseModel):
    symbol: str
    exchange: Exchange
    from_time_msc: int
    to_time_msc: int
    page: int
    total_pages: int
    next_page: int | None
    trades: list[TradeOut]
