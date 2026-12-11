"""Real responses of the running app, validated against openapi.yaml."""

from profit_bridge.profit.fake_client import DISCONNECTED

from testkit.app_builder import NOW_MSC, build_test_app, http_client
from testkit.contracts import assert_conforms, load_openapi, openapi_schema_validator

OPENAPI = load_openapi()
QUERY = {"symbol": "PETR4", "exchange": "B", "from_time_msc": NOW_MSC - 60_000}


def test_health_conforms() -> None:
    app, _ = build_test_app()

    body = http_client(app).get("/v1/health").json()

    assert_conforms(openapi_schema_validator(OPENAPI, "HealthResponse"), body)


def test_a_page_of_trades_conforms() -> None:
    app, _ = build_test_app()

    body = http_client(app).get("/v1/trades", params={**QUERY, "to_time_msc": NOW_MSC}).json()

    assert_conforms(openapi_schema_validator(OPENAPI, "TradesPage"), body)


def test_every_problem_the_trades_operation_answers_conforms() -> None:
    app, fake = build_test_app()
    http = http_client(app)
    validator = openapi_schema_validator(OPENAPI, "Problem")
    old = NOW_MSC - 31 * 86_400_000
    bodies = [
        http.get("/v1/trades", params={**QUERY, "to_time_msc": 0}).json(),
        http.get("/v1/trades", params={**QUERY, "symbol": "XXXX11", "to_time_msc": NOW_MSC}).json(),
        http.get(
            "/v1/trades", params={**QUERY, "from_time_msc": old, "to_time_msc": old + 1}
        ).json(),
    ]
    fake.set_connection(DISCONNECTED)
    bodies.append(http.get("/v1/trades", params={**QUERY, "to_time_msc": NOW_MSC}).json())

    for body in bodies:
        assert_conforms(validator, body)
    assert [b["code"] for b in bodies] == [
        "ValidationError",
        "SymbolNotFound",
        "HistoryPeriodLimit",
        "MarketDataUnavailable",
    ]
