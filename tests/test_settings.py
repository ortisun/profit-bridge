import pytest

from profit_bridge.secrets import MissingCredentials, read_credentials
from profit_bridge.settings import BridgeSettings, SettingsError


def test_an_empty_environment_serves_the_fake_on_the_loopback() -> None:
    settings = BridgeSettings.from_env({})

    assert (settings.backend, settings.host, settings.history_window_seconds) == (
        "fake",
        "127.0.0.1",
        60,
    )


@pytest.mark.parametrize(
    "env",
    [
        {"PROFIT_BRIDGE_CLIENT_BACKEND": "mt5"},
        {"PROFIT_BRIDGE_HISTORY_WINDOW_SECONDS": "0"},
        {"PROFIT_BRIDGE_HISTORY_TIMEOUT_SECONDS": "nan"},
    ],
)
def test_a_value_the_bridge_cannot_use_stops_the_boot(env: dict[str, str]) -> None:
    with pytest.raises(SettingsError):
        BridgeSettings.from_env(env)


def test_the_real_backend_names_every_missing_credential() -> None:
    with pytest.raises(MissingCredentials, match="PROFIT_BRIDGE_USER, PROFIT_BRIDGE_PASSWORD"):
        read_credentials({"PROFIT_BRIDGE_ACTIVATION_KEY": "k"})


def test_credentials_never_print_their_values() -> None:
    credentials = read_credentials(
        {
            "PROFIT_BRIDGE_ACTIVATION_KEY": "key-1",
            "PROFIT_BRIDGE_USER": "user-1",
            "PROFIT_BRIDGE_PASSWORD": "secret-1",
        }
    )

    assert "secret-1" not in repr(credentials) and "key-1" not in repr(credentials)
