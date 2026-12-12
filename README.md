# profit-bridge

A gateway between Nelogica's ProfitDLL on Windows and anything that wants to
read B3 through it. It is a FastAPI service with a REST v1 API, and it is the
only code that loads the DLL. Clients talk to it over HTTP and never touch the
DLL. It is the sibling of [mt5-bridge](https://github.com/ortisun/mt5-bridge)
and follows the same rules.

The bridge has no strategy, signal or portfolio logic. Version 0.1.0 does two
things:

- reports the state of the DLL's login, licence activation and market-data
  connection (`GET /v1/health`);
- reads the trades of a symbol by date range, in pages of a fixed span of
  time (`GET /v1/trades`, [docs/history-ranges.md](docs/history-ranges.md)).
  Each trade carries its price, quantity, the buying and selling brokers
  and the aggressor side, as the DLL reports them.

It sends no orders, streams nothing and reads no order book yet. The DLL can
do all three; they come after the market data has been run against a licensed
DLL.

## Status

No line of this repository has run against a real ProfitDLL: the owner has no
licence yet. The DLL's signatures and codes come from a community wrapper and
are listed, with their source and date, in
[docs/design-rules.md](docs/design-rules.md#116-for-this-bridge). Until they are
checked against Nelogica's manual, `backend=real` is untested.

## The contract

[`contracts/profit_bridge/openapi.yaml`](contracts/profit_bridge/openapi.yaml)
(OpenAPI 3.1, `info.version` `0.1.0`) is the source of truth for the server and
for every client.

- Prices and money travel as decimal strings in fixed-point form, never as
  JSON numbers. Times are milliseconds since the Unix epoch, UTC.
- Every 4xx and 5xx response is a Problem Details document (RFC 9457).
  [`docs/errors.md`](docs/errors.md) lists the problem types and the DLL
  return codes behind them.
- An API change edits the contract in the same commit as the server code.
  `tests/contracts/` checks that the document declares exactly the routes
  the app serves and that real responses conform to it.
- Clients depend on the contract and nothing else in this repository.

The release version and the contract version are separate numbers; the
procedure is in [`docs/release.md`](docs/release.md).

## Layout

```
contracts/profit_bridge/  the REST contract
src/profit_bridge/api/    routes, response models, problem documents
src/profit_bridge/core/   paging of a date range
src/profit_bridge/profit/ ProfitClient protocol, fake DLL, ABI, real client, conversions
tests/                    unit and contract tests; the real client over a stub library
tools/                    release helpers
docs/                     paging, errors, design rules, release procedure
```

## Development and tests

Python 3.14 and [uv](https://docs.astral.sh/uv/). From the repository root:

```bash
make sync
```

```bash
make check
```

`make check` runs the lock-file check, Ruff (lint and format), Pyright in
strict mode, import-linter, the tests and the build;
[CONTRIBUTING.md](CONTRIBUTING.md) has the steps and the rules for commits,
branches and the contract version.

Every API test runs on macOS or Linux against `profit.fake_client.FakeProfitClient`,
a deterministic fake DLL. `tests/profit/test_real_client.py` runs the real
client's request cycle over a stub library on any platform. What no test
covers: the ABI itself (structure layouts, stdcall), the DLL's real answers
and the Windows host.

## Running it

```bash
uv run --locked python -m profit_bridge.main
```

Settings come from the environment:

| Variable | Default | Value |
| --- | --- | --- |
| `PROFIT_BRIDGE_CLIENT_BACKEND` | `fake` | `fake` serves deterministic demo data on any platform; `real` loads the DLL (Windows) |
| `PROFIT_BRIDGE_HOST`, `PROFIT_BRIDGE_PORT` | `127.0.0.1`, `8766` | where the API listens |
| `PROFIT_BRIDGE_DLL_PATH` | `ProfitDLL64.dll` | the DLL from Nelogica's `ProfitDLL.zip` |
| `PROFIT_BRIDGE_HISTORY_WINDOW_SECONDS` | `60` | the span of time of one page of trades |
| `PROFIT_BRIDGE_HISTORY_TIMEOUT_SECONDS` | `30` | how long one history request may take |
| `PROFIT_BRIDGE_ACTIVATION_KEY`, `PROFIT_BRIDGE_USER`, `PROFIT_BRIDGE_PASSWORD` | | the licence's key and the Nelogica login; `real` needs all three |

The credentials are variables of the user that runs the service, never a file
in this repository, and the API never returns them. The API has no client
authentication: whoever reaches the port can read everything it serves, so
bind it to the loopback or to the guest's address behind a firewall rule.

There is no install script for the Windows guest yet; it comes with the first
run against a licensed DLL.

## Design rules

Comments cite design rules by number (`plan §116`, `rule 33`, `ADR-079`).
[`docs/design-rules.md`](docs/design-rules.md) states the rule behind each one.

## Licence

No licence has been chosen yet; see [CONTRIBUTING.md](CONTRIBUTING.md).
