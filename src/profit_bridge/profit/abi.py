"""The ProfitDLL ABI the real client uses: structures, callback types and signatures.

Taken from the community wrapper and not yet checked against Nelogica's manual
(docs/design-rules.md §116). The DLL calls back with stdcall on its own thread.
Only this module and ``real_client.py`` import ``ctypes`` (import-linter).
"""

import ctypes
import sys
from ctypes import (
    POINTER,
    Structure,
    c_double,
    c_int,
    c_int32,
    c_longlong,
    c_size_t,
    c_ubyte,
    c_uint,
    c_ushort,
    c_wchar_p,
)

if sys.platform == "win32":
    from ctypes import WINFUNCTYPE as _function_type
else:
    # Lets the module load where the DLL cannot, so its types are checked everywhere.
    from ctypes import CFUNCTYPE as _function_type

TC_IS_EDIT = 1
TC_LAST_PACKET = 2


class SystemTime(Structure):
    """Win32 SYSTEMTIME, in B3 local time."""

    _fields_ = [
        ("wYear", c_ushort),
        ("wMonth", c_ushort),
        ("wDayOfWeek", c_ushort),
        ("wDay", c_ushort),
        ("wHour", c_ushort),
        ("wMinute", c_ushort),
        ("wSecond", c_ushort),
        ("wMilliseconds", c_ushort),
    ]
    wYear: int
    wMonth: int
    wDayOfWeek: int
    wDay: int
    wHour: int
    wMinute: int
    wSecond: int
    wMilliseconds: int


class TConnectorTrade(Structure):
    """Filled by ``TranslateTrade``; ``Version`` must be 0 before the call."""

    _fields_ = [
        ("Version", c_ubyte),
        ("TradeDate", SystemTime),
        ("TradeNumber", c_uint),
        ("Price", c_double),
        ("Quantity", c_longlong),
        ("Volume", c_double),
        ("BuyAgent", c_int),
        ("SellAgent", c_int),
        ("TradeType", c_ubyte),
    ]
    Version: int
    TradeDate: SystemTime
    TradeNumber: int
    Price: float
    Quantity: int
    Volume: float
    BuyAgent: int
    SellAgent: int
    TradeType: int


class TConnectorAssetIdentifier(Structure):
    _fields_ = [
        ("Version", c_ubyte),
        ("Ticker", c_wchar_p),
        ("Exchange", c_wchar_p),
        ("FeedType", c_ubyte),
    ]
    Version: int
    Ticker: str | None
    Exchange: str | None
    FeedType: int


class TAssetID(Structure):
    _fields_ = [
        ("ticker", c_wchar_p),
        ("bolsa", c_wchar_p),
        ("feed", c_int),
    ]
    ticker: str | None
    bolsa: str | None
    feed: int


StateCallback = _function_type(None, c_int32, c_int32)
ProgressCallback = _function_type(None, TAssetID, c_int32)
TradeCallbackV2 = _function_type(None, TConnectorAssetIdentifier, c_size_t, c_uint)
InvalidTickerCallback = _function_type(None, POINTER(TConnectorAssetIdentifier))
DailyCallback = _function_type(
    None,
    TAssetID,
    c_wchar_p,
    *(c_double,) * 10,
    *(c_int32,) * 7,
)


def load(path: str) -> ctypes.CDLL:
    """Load the DLL and declare the signatures the real client calls."""
    if sys.platform != "win32":
        raise OSError("ProfitDLL is a Windows library; set PROFIT_BRIDGE_CLIENT_BACKEND=fake")
    library = ctypes.WinDLL(path)
    # The eight callback slots after the password: state, trade, daily, price book,
    # offer book, history trade, progress, tiny book. Unused slots are passed as null.
    library.DLLInitializeMarketLogin.argtypes = [
        c_wchar_p,
        c_wchar_p,
        c_wchar_p,
        StateCallback,
        c_wchar_p,
        DailyCallback,
        c_wchar_p,
        c_wchar_p,
        c_wchar_p,
        ProgressCallback,
        c_wchar_p,
    ]
    library.DLLInitializeMarketLogin.restype = c_int
    library.DLLFinalize.argtypes = []
    library.DLLFinalize.restype = c_int
    library.SetHistoryTradeCallbackV2.argtypes = [TradeCallbackV2]
    library.SetHistoryTradeCallbackV2.restype = c_int
    library.SetInvalidTickerCallback.argtypes = [InvalidTickerCallback]
    library.SetInvalidTickerCallback.restype = c_int
    library.GetHistoryTrades.argtypes = [c_wchar_p, c_wchar_p, c_wchar_p, c_wchar_p]
    library.GetHistoryTrades.restype = c_int
    library.TranslateTrade.argtypes = [c_size_t, POINTER(TConnectorTrade)]
    library.TranslateTrade.restype = c_int
    return library
