# Trades by date range

Trades are asked for by date range, never by quantity:

```
GET /v1/trades?symbol=WINZ26&exchange=F&from_time_msc=1796907600000&to_time_msc=1796911200000&page=1
```

The range starts inclusive and ends exclusive, in milliseconds since the Unix
epoch, UTC. `exchange` is the DLL's code: `F` for B3's derivatives (minis,
futures), `B` for its equities.

## A page is a window of time

The DLL answers one history request with every trade of its range, however
many there are. So the bridge cuts the range into windows of
`PROFIT_BRIDGE_HISTORY_WINDOW_SECONDS` (60 by default) and asks the DLL for one
window per page:

```
total_pages = ceil((to_time_msc - from_time_msc) / (window seconds × 1000))
```

`total_pages` is in every answer and is the same for every page, so a client
can read pages in any order. Read page 1, then follow `next_page` until it is
null.

```json
{
  "symbol": "WINZ26",
  "exchange": "F",
  "from_time_msc": 1796907600000,
  "to_time_msc": 1796911200000,
  "page": 1,
  "total_pages": 60,
  "next_page": 2,
  "trades": [{ "time_msc": 1796907600012, "price": "130005", "aggressor": "BUY", "...": "..." }]
}
```

- A page holds every trade of its window, so its size follows the market: a
  busy minute of the mini index holds thousands, a night none. An empty page
  is not the end of the range; only `next_page: null` is.
- Trades come oldest first; two trades of one millisecond are ordered by
  `trade_number`.
- The DLL's server keeps about 30 days of trades. A range that starts earlier
  is refused with `history-period-limit`.

## How the bridge asks the DLL

`GetHistoryTrades` takes whole seconds of B3 local time, and the wrapper does
not say whether its end is inclusive. The bridge asks from the second that
holds the window's start to one second past its end, then keeps only the
trades inside the window. A trade at a window's boundary therefore lands in
exactly one page.

The bridge sends one history request at a time. When a request times out, the
trades the DLL still sends for it are kept apart, and the next request waits
for that one to end, up to the same timeout, before it asks the DLL anything.

## What has been tried

The paging and the request cycle are tested over the fake DLL and over a stub
of the library (`tests/core/test_history_paging.py`, `tests/api/test_trades.py`,
`tests/profit/test_real_client.py`). Not tried: a real DLL, how long it takes
to answer a window, whether it reports progress 100 for a window with no
trades, and what an edited trade (`TC_IS_EDIT`) changes.
