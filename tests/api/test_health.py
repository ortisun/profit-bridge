from testkit.app_builder import build_test_app, http_client


def test_a_connected_dll_is_ok() -> None:
    app, _ = build_test_app()

    body = http_client(app).get("/v1/health").json()

    assert (body["status"], body["market_data_connected"], body["market_data"]) == (
        "ok",
        True,
        "CONNECTED",
    )


def test_a_dll_that_has_reported_nothing_is_degraded() -> None:
    app, _ = build_test_app(connected=False)

    body = http_client(app).get("/v1/health").json()

    assert body["status"] == "degraded"
    assert (body["login"], body["activation"], body["market_data"]) == (None, None, None)
