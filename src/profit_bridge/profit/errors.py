"""Failures of a ProfitDLL client, each carrying the DLL's return code when there is one.

The ``NL_*`` codes are those the community wrapper documents (docs/design-rules.md §116).
"""

NL_OK = 0
NL_INTERNAL_ERROR = 0x80000001
NL_NOT_INITIALIZED = 0x80000002
NL_INVALID_ARGS = 0x80000003
NL_WAITING_SERVER = 0x80000004
NL_NO_LOGIN = 0x80000005
NL_NO_LICENSE = 0x80000006
NL_INVALID_TICKER = 0x8000001F
NL_HISTORY_PERIOD_LIMIT = 0x8000002E


class ProfitError(Exception):
    def __init__(self, detail: str, *, nl_code: int | None = None) -> None:
        super().__init__(detail)
        self.nl_code = nl_code


class MarketDataUnavailable(ProfitError):
    """The DLL is not logged in, not activated or not connected to market data."""


class UnknownSymbol(ProfitError):
    pass


class HistoryPeriodLimit(ProfitError):
    """The server refused a history range that starts too far back (30 days, per the wrapper)."""


class HistoryTimeout(ProfitError):
    """A history request did not report its end within the bridge's timeout."""


def error_of(nl_code: int, detail: str) -> ProfitError:
    """The failure a non-zero return code of a DLL call stands for."""
    if nl_code == NL_HISTORY_PERIOD_LIMIT:
        return HistoryPeriodLimit(detail, nl_code=nl_code)
    if nl_code == NL_INVALID_TICKER:
        return UnknownSymbol(detail, nl_code=nl_code)
    if nl_code in (NL_NOT_INITIALIZED, NL_NO_LOGIN, NL_NO_LICENSE, NL_WAITING_SERVER):
        return MarketDataUnavailable(detail, nl_code=nl_code)
    return ProfitError(detail, nl_code=nl_code)
