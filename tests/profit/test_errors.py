import pytest

from profit_bridge.profit.errors import (
    NL_HISTORY_PERIOD_LIMIT,
    NL_INTERNAL_ERROR,
    NL_INVALID_TICKER,
    NL_NO_LICENSE,
    HistoryPeriodLimit,
    MarketDataUnavailable,
    ProfitError,
    UnknownSymbol,
    error_of,
)


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (NL_HISTORY_PERIOD_LIMIT, HistoryPeriodLimit),
        (NL_INVALID_TICKER, UnknownSymbol),
        (NL_NO_LICENSE, MarketDataUnavailable),
        (NL_INTERNAL_ERROR, ProfitError),
    ],
)
def test_a_return_code_becomes_the_failure_it_stands_for(
    code: int, expected: type[ProfitError]
) -> None:
    error = error_of(code, "refused")

    assert type(error) is expected
    assert error.nl_code == code
