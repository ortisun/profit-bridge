# Errors

Every 4xx and 5xx response is a Problem Details document (RFC 9457), sent as
`application/problem+json`. A client tells problems apart by `type` or by
`code`, never by `title` or `detail`, which are for people.

| Member | What it holds |
| --- | --- |
| `type` | `urn:profit-bridge:problem:<name>`, or `about:blank` for a status the HTTP layer raised (unknown path, method not allowed) |
| `title`, `status`, `detail`, `instance` | the standard members: a fixed summary, the HTTP status, what went wrong this time, the request path |
| `code` | a stable name, one per `type` |
| `retryable` | true when the same request can succeed later |
| `nl_code` | the `NL_*` return code of the DLL call that failed, or null |
| `errors` | on a validation problem only: each invalid value, located by `in` and `parameter` |

## Problem types

The catalogue is `CATALOGUE` in `src/profit_bridge/api/errors.py`.

| `type` (after `urn:profit-bridge:problem:`) | Status | `code` | Retryable | When |
| --- | --- | --- | --- | --- |
| `symbol-not-found` | 404 | `SymbolNotFound` | no | the DLL does not know the symbol on that exchange |
| `validation-error` | 422 | `ValidationError` | no | a query value is missing or invalid, the range ends at or before its start, or the page is outside `1..total_pages` |
| `history-period-limit` | 422 | `HistoryPeriodLimit` | no | the DLL's server refuses the range because it starts too far back (`NL_HISTORY_PERIOD_LIMIT`) |
| `internal-error` | 500 | `InternalError` | no | the bridge failed; the body never quotes the cause, the log has it |
| `dll-error` | 502 | `DllError` | no | the DLL returned a code the bridge does not map; `nl_code` holds it |
| `market-data-unavailable` | 503 | `MarketDataUnavailable` | yes, `Retry-After: 5` | the DLL is not logged in, not activated or not connected to market data |
| `history-timeout` | 504 | `HistoryTimeout` | yes | the DLL did not end the history request within `PROFIT_BRIDGE_HISTORY_TIMEOUT_SECONDS`, or an earlier request has still not ended |

## The return codes the bridge maps

| `NL_*` code | Value | Problem |
| --- | --- | --- |
| `NL_INVALID_TICKER` | `0x8000001F` | `symbol-not-found` |
| `NL_HISTORY_PERIOD_LIMIT` | `0x8000002E` | `history-period-limit` |
| `NL_NOT_INITIALIZED`, `NL_WAITING_SERVER`, `NL_NO_LOGIN`, `NL_NO_LICENSE` | `0x80000002`, `0x80000004`, `0x80000005`, `0x80000006` | `market-data-unavailable` |
| any other | | `dll-error` |

The values come from the community wrapper, not from Nelogica's manual
([design-rules.md](design-rules.md#116-for-this-bridge)).
