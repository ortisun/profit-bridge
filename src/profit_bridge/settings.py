"""Bridge configuration, read only from the environment (plan §112).

Secrets are read apart, by ``secrets.py``.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

Backend = Literal["fake", "real"]


class SettingsError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class BridgeSettings:
    host: str
    port: int
    backend: Backend
    dll_path: str
    history_window_seconds: int
    history_timeout_seconds: float

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> BridgeSettings:
        backend = env.get("PROFIT_BRIDGE_CLIENT_BACKEND", "fake")
        if backend not in ("fake", "real"):
            raise SettingsError(f"PROFIT_BRIDGE_CLIENT_BACKEND is {backend!r}; use fake or real")
        window = int(env.get("PROFIT_BRIDGE_HISTORY_WINDOW_SECONDS", "60"))
        if window < 1:
            raise SettingsError("PROFIT_BRIDGE_HISTORY_WINDOW_SECONDS must be at least 1")
        timeout = float(env.get("PROFIT_BRIDGE_HISTORY_TIMEOUT_SECONDS", "30"))
        if not timeout > 0:
            raise SettingsError("PROFIT_BRIDGE_HISTORY_TIMEOUT_SECONDS must be above 0")
        return cls(
            host=env.get("PROFIT_BRIDGE_HOST", "127.0.0.1"),
            port=int(env.get("PROFIT_BRIDGE_PORT", "8766")),
            backend=backend,
            dll_path=env.get("PROFIT_BRIDGE_DLL_PATH", "ProfitDLL64.dll"),
            history_window_seconds=window,
            history_timeout_seconds=timeout,
        )
