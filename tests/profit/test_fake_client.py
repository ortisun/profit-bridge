from decimal import Decimal

import pytest

from profit_bridge.profit.errors import (
    NL_HISTORY_PERIOD_LIMIT,
    HistoryPeriodLimit,
    MarketDataUnavailable,
    UnknownSymbol,
)
from profit_bridge.profit.fake_client import DISCONNECTED, FakeProfitClient
from profit_bridge.profit.models import Exchange, ProfitCredentials, Trade

NOW_MSC = 1_796_907_600_000
THIRTY_DAYS_MSC = 30 * 86_400_000


def connected_fake() -> FakeProfitClient:
    fake = FakeProfitClient(now_msc=lambda: NOW_MSC)
    fake.connect(ProfitCredentials(activation_key="k", user="u", password="p"))
    return fake


def test_a_range_holds_its_start_and_not_its_end() -> None:
    trades = connected_fake().history_trades("WINZ26", Exchange.BMF, NOW_MSC - 1000, NOW_MSC)

    assert [t.time_msc - NOW_MSC for t in trades] == [-1000, -750, -500, -250]


def test_the_first_trade_matches_the_hand_computation() -> None:
    # number 7187630396: mod 7 = 2, mod 5 = 1, mod 3 = 2 (a cross), mod 4 = 0.
    first = connected_fake().history_trades("WINZ26", Exchange.BMF, NOW_MSC - 1000, NOW_MSC)[0]

    assert first == Trade(
        symbol="WINZ26",
        exchange=Exchange.BMF,
        time_msc=NOW_MSC - 1000,
        trade_number=7_187_630_396,
        price=Decimal("129995"),
        quantity=2,
        volume=Decimal("259990"),
        buy_agent=100,
        sell_agent=202,
        trade_type="CROSS_TRADE",
        aggressor=None,
        edit=False,
    )


def test_a_range_older_than_thirty_days_is_refused_like_the_server_does() -> None:
    with pytest.raises(HistoryPeriodLimit) as refused:
        connected_fake().history_trades(
            "WINZ26", Exchange.BMF, NOW_MSC - THIRTY_DAYS_MSC - 1, NOW_MSC
        )

    assert refused.value.nl_code == NL_HISTORY_PERIOD_LIMIT


def test_a_symbol_on_the_wrong_exchange_is_unknown() -> None:
    with pytest.raises(UnknownSymbol):
        connected_fake().history_trades("WINZ26", Exchange.BOVESPA, NOW_MSC - 1000, NOW_MSC)


def test_nothing_is_read_while_market_data_is_down() -> None:
    fake = connected_fake()
    fake.set_connection(DISCONNECTED)

    with pytest.raises(MarketDataUnavailable):
        fake.history_trades("WINZ26", Exchange.BMF, NOW_MSC - 1000, NOW_MSC)
