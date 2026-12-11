# Design rules cited in the code

Comments, docstrings and contract descriptions cite rules by number. The
numbers are those of `ortisun/mt5-bridge`, so a rule reads the same in both
bridges. This page states the rule behind each citation used here.

## Plan sections (`plan §N`)

| Citation | Rule it points to |
| --- | --- |
| §112 Security | Secrets never live in code, configuration files or logs. Configuration comes from the environment. |
| §116 Technical sources | Behaviour taken from external documentation records the source and the date it was reviewed. |

### §116 for this bridge

Nelogica's manual ships inside `ProfitDLL.zip`, which only a licence holder
downloads. Until the owner has a licence, the ABI in `profit/abi.py`, the
`NL_*` codes in `profit/errors.py`, the trade types in `profit/models.py` and
the connection results in `profit/conversions.py` come from the community
project [diogojrdev/profitdll-wrapper](https://github.com/diogojrdev/profitdll-wrapper)
(MIT licence, version 0.4.1, commit `ed743bd`), reviewed on 2026-12-11. That project reports
being run against the DLL and Nelogica's simulator; this repository has not
run them. Check each of them against the manual when the licence arrives,
and record the result here with its date.

Facts taken from that source that the code depends on:

- `DLLInitializeMarketLogin` takes the activation key, the user, the password
  and eight callbacks, the progress callback being the tenth argument.
- A history request ends with progress 100 or a trade flagged
  `TC_LAST_PACKET`; `TranslateTrade` must run inside the trade callback, with
  `Version` set to 0.
- Trade times are B3 local time; `GetHistoryTrades` takes dates as
  `dd/mm/yyyy HH:MM:SS`, in B3 local time.
- The server refuses a history range that starts more than 30 days back
  (`NL_HISTORY_PERIOD_LIMIT`).
- The DLL supports one session per process: after `DLLFinalize` a new login
  in the same process does not connect.

## Numbered rules (`rule N`)

| Citation | Rule |
| --- | --- |
| rule 30 | The time unit of every external source is declared and validated, never inferred from the size of the number. |
| rule 33 | Prices, quantities and money use `Decimal`. Conversion from the DLL's doubles happens at one tested boundary. |

## Decision records (`ADR-NNN`)

| Citation | Decision |
| --- | --- |
| ADR-079 | Credentials come from environment variables of the user that runs the service. None is written to the repository, to a configuration file or to a log. |
