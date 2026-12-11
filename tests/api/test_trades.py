from profit_bridge.profit.errors import NL_HISTORY_PERIOD_LIMIT
from profit_bridge.profit.fake_client import DISCONNECTED

from testkit.app_builder import NOW_MSC, build_test_app, http_client

# Two and a half windows of 60 s, ending at the fixed clock.
FROM_MSC = NOW_MSC - 150_000


def trades_query(**overrides: str | int) -> dict[str, str | int]:
    query: dict[str, str | int] = {
        "symbol": "WINZ26",
        "exchange": "F",
        "from_time_msc": FROM_MSC,
        "to_time_msc": NOW_MSC,
    }
    query.update(overrides)
    return query


def test_the_first_page_is_one_full_window_and_names_the_next() -> None:
    app, _ = build_test_app()

    body = http_client(app).get("/v1/trades", params=trades_query()).json()

    assert (body["page"], body["total_pages"], body["next_page"]) == (1, 3, 2)
    assert len(body["trades"]) == 240
    assert body["trades"][0]["time_msc"] == FROM_MSC


def test_the_last_page_is_shorter_and_ends_before_the_range_end() -> None:
    app, _ = build_test_app()

    body = http_client(app).get("/v1/trades", params=trades_query(page=3)).json()

    assert body["next_page"] is None
    assert len(body["trades"]) == 120
    assert body["trades"][-1]["time_msc"] == NOW_MSC - 250


def test_prices_travel_as_fixed_point_strings() -> None:
    app, _ = build_test_app()

    trade = http_client(app).get("/v1/trades", params=trades_query()).json()["trades"][0]

    assert isinstance(trade["price"], str)
    assert "E" not in trade["volume"]


def test_an_empty_range_is_a_validation_problem_on_its_end() -> None:
    app, _ = build_test_app()

    response = http_client(app).get("/v1/trades", params=trades_query(to_time_msc=FROM_MSC))

    assert response.status_code == 422
    assert response.json()["errors"][0]["parameter"] == "to_time_msc"


def test_a_page_past_the_last_is_a_validation_problem_on_the_page() -> None:
    app, _ = build_test_app()

    response = http_client(app).get("/v1/trades", params=trades_query(page=4))

    assert response.status_code == 422
    assert response.json()["errors"][0]["parameter"] == "page"


def test_a_missing_exchange_is_located_in_the_query() -> None:
    app, _ = build_test_app()
    query = trades_query()
    del query["exchange"]

    errors = http_client(app).get("/v1/trades", params=query).json()["errors"]

    assert errors == [{"in": "query", "parameter": "exchange", "detail": "Field required"}]


def test_an_unknown_symbol_is_not_found() -> None:
    app, _ = build_test_app()

    response = http_client(app).get("/v1/trades", params=trades_query(symbol="XXXX11"))

    assert response.status_code == 404
    assert response.json()["code"] == "SymbolNotFound"


def test_a_range_the_server_refuses_carries_the_dll_code() -> None:
    app, _ = build_test_app()
    too_old = NOW_MSC - 31 * 86_400_000

    response = http_client(app).get(
        "/v1/trades", params=trades_query(from_time_msc=too_old, to_time_msc=too_old + 60_000)
    )

    assert response.status_code == 422
    assert (response.json()["code"], response.json()["nl_code"]) == (
        "HistoryPeriodLimit",
        NL_HISTORY_PERIOD_LIMIT,
    )


def test_a_dll_without_market_data_asks_the_client_to_retry() -> None:
    app, fake = build_test_app()
    fake.set_connection(DISCONNECTED)

    response = http_client(app).get("/v1/trades", params=trades_query())

    assert response.status_code == 503
    assert response.headers["Retry-After"] == "5"
    assert response.json()["retryable"] is True
