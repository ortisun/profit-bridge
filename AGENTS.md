# Profit bridge

Rules for this repository. The contract is in `contracts/profit_bridge/`.

- The bridge is a standalone uv project (`profit_bridge`, its own `.venv` and `uv.lock`). It
  imports no client project and no client project imports it; clients use the contract files
  only. Run its commands from the repository root: `make check` (lint, format, types, import
  rule, tests, build).
- Commits follow Conventional Commits and never carry a `Co-authored-by` trailer; branches follow
  Git Flow. The rules are in [CONTRIBUTING.md](CONTRIBUTING.md); releases, tags and release notes
  follow [docs/release.md](docs/release.md) and are the owner's to make.
- `ctypes` is imported only in `src/profit_bridge/profit/abi.py` and `profit/real_client.py`, and
  `api` and `core` reach the DLL only through the `ProfitClient` protocol (import-linter enforces
  both). Every API test runs against the deterministic fake DLL in `profit/fake_client.py`; the
  real client's request cycle is tested over a stub library in `tests/profit/test_real_client.py`.
- The ABI in `profit/abi.py` comes from a community wrapper, not from Nelogica's manual
  ([docs/design-rules.md](docs/design-rules.md) §116). A change to it, or a claim about how the DLL
  behaves, needs a run against a licensed DLL; say in the pull request whether that run happened.
- An API change edits `contracts/profit_bridge/` in the same commit as the server code, and the
  tests in `tests/contracts/` must keep passing.
- The DLL, its manual and its licence are Nelogica's: never commit `ProfitDLL*.dll`, the manual or
  an activation key. Credentials come only from environment variables set on the machine
  (`PROFIT_BRIDGE_ACTIVATION_KEY`, `PROFIT_BRIDGE_USER`, `PROFIT_BRIDGE_PASSWORD`); the API never
  returns them. The API has no client authentication: access control is the network's job.
- The Windows guest of the owner (UTM) also runs the MT5 bridge, which trades a demo account during
  B3 hours. Do not install, restart or load the guest for this bridge from 11:50 to 21:10 UTC on
  weekdays, and never touch `C:\mt5-bridge`.
- Comments cite the design rules by number (`plan §N`, `ADR-NNN`, `rule N`); see
  [docs/design-rules.md](docs/design-rules.md) for what each one says.
