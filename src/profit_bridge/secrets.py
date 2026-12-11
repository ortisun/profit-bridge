"""The DLL's credentials, from environment variables of the user that runs the service (ADR-079).

None is written to the repository, to a configuration file or to a log.
"""

from collections.abc import Mapping

from profit_bridge.profit.models import ProfitCredentials

_NAMES = (
    "PROFIT_BRIDGE_ACTIVATION_KEY",
    "PROFIT_BRIDGE_USER",
    "PROFIT_BRIDGE_PASSWORD",
)


class MissingCredentials(ValueError):
    pass


def read_credentials(env: Mapping[str, str]) -> ProfitCredentials:
    missing = [name for name in _NAMES if not env.get(name)]
    if missing:
        raise MissingCredentials(f"set {', '.join(missing)}")
    return ProfitCredentials(
        activation_key=env[_NAMES[0]], user=env[_NAMES[1]], password=env[_NAMES[2]]
    )
