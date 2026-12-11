"""The contract file is well-formed and matches the routes the app serves."""

from typing import Any

from profit_bridge.api.errors import CATALOGUE

from testkit.app_builder import build_test_app
from testkit.contracts import load_openapi

METHODS = {"get", "post", "patch", "delete", "put"}


def operations(document: dict[str, Any]) -> set[tuple[str, str]]:
    return {
        (method, path)
        for path, entries in document["paths"].items()
        for method in entries
        if method in METHODS
    }


def test_the_contract_declares_exactly_the_operations_the_app_serves() -> None:
    app, _ = build_test_app()

    assert operations(load_openapi()) == operations(app.openapi())


def test_the_app_reports_the_contract_version() -> None:
    app, _ = build_test_app()

    assert app.version == load_openapi()["info"]["version"]


def test_every_error_response_is_a_problem_document() -> None:
    document = load_openapi()
    problem = {"$ref": "#/components/schemas/Problem"}

    for path, entries in document["paths"].items():
        for method, operation in entries.items():
            for status, response in operation["responses"].items():
                if not status.startswith(("4", "5")):
                    continue
                name = response["$ref"].rsplit("/", 1)[1]
                content = document["components"]["responses"][name]["content"]
                assert set(content) == {"application/problem+json"}, f"{method} {path} {status}"
                assert content["application/problem+json"]["schema"] == problem


def test_every_status_of_the_catalogue_is_declared_by_the_trades_operation() -> None:
    declared = set(load_openapi()["paths"]["/v1/trades"]["get"]["responses"])

    assert {str(problem.status) for problem in CATALOGUE} <= declared
