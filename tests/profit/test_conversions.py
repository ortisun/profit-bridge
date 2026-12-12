from decimal import Decimal

from profit_bridge.profit.conversions import (
    aggressor_of,
    b3_local_to_time_msc,
    connection_status,
    decimal_of,
    dll_date_text,
    history_request_texts,
    trade_type_name,
)
from profit_bridge.profit.models import Aggressor

# 2026-12-10 13:00:00 UTC is 10:00:00 in São Paulo (UTC-3, no daylight time since 2019).
NOON_UTC_MSC = 1_796_907_600_000


class TestDllDates:
    def test_a_utc_instant_is_written_as_the_b3_local_second_that_holds_it(self) -> None:
        assert dll_date_text(NOON_UTC_MSC + 999) == "10/12/2026 10:00:00"

    def test_the_request_ends_one_second_past_the_range_rounded_up(self) -> None:
        start, end = history_request_texts(NOON_UTC_MSC, NOON_UTC_MSC + 60_500)

        assert (start, end) == ("10/12/2026 10:00:00", "10/12/2026 10:01:02")

    def test_a_b3_local_trade_time_becomes_utc_milliseconds(self) -> None:
        assert b3_local_to_time_msc(2026, 12, 10, 10, 0, 0, 123) == NOON_UTC_MSC + 123


class TestTradeType:
    def test_the_aggressor_comes_from_the_two_aggression_types_only(self) -> None:
        assert [aggressor_of(code) for code in (2, 3, 1, 4)] == [
            Aggressor.BUY,
            Aggressor.SELL,
            None,
            None,
        ]

    def test_a_code_without_a_name_keeps_its_number(self) -> None:
        assert (trade_type_name(13), trade_type_name(99)) == ("RLP", "CODE_99")


def test_a_double_becomes_the_decimal_it_prints_as() -> None:
    assert decimal_of(0.1) == Decimal("0.1")


class TestConnectionStatus:
    def test_market_data_is_ready_with_login_activation_and_market_data_up(self) -> None:
        status = connection_status({0: 0, 3: 0, 2: 4})

        assert status.market_data_ready

    def test_a_connection_not_yet_reported_is_none(self) -> None:
        status = connection_status({})

        assert (status.login, status.activation, status.market_data) == (None, None, None)

    def test_a_degraded_market_data_link_is_not_ready(self) -> None:
        status = connection_status({0: 0, 3: 0, 2: 5})

        assert status.market_data == "PERFORMANCE_WARNING"
        assert not status.market_data_ready

    def test_a_result_without_a_name_keeps_its_number(self) -> None:
        assert connection_status({0: 9}).login == "CODE_9"
