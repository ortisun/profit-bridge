"""Problem Details for HTTP APIs (RFC 9457): the one error format of the bridge.

Every 4xx/5xx body is an ``application/problem+json`` document with the
standard members and the bridge's own ``code``, ``retryable`` and ``nl_code``
(the DLL's return code); a validation problem also carries ``errors``. The
catalogue below is the single source of every problem type; ``docs/errors.md``
lists the same types for clients.
"""

from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from profit_bridge.profit.errors import (
    HistoryPeriodLimit,
    HistoryTimeout,
    MarketDataUnavailable,
    ProfitError,
    UnknownSymbol,
)

PROBLEM_MEDIA_TYPE = "application/problem+json"
# A URN, not a URL: the type is an identifier a client compares as a string.
PROBLEM_TYPE_PREFIX = "urn:profit-bridge:problem:"
ABOUT_BLANK = "about:blank"


@dataclass(frozen=True, slots=True)
class ProblemType:
    slug: str
    title: str
    status: int
    code: str
    retryable: bool = False
    # RFC 9110 §10.2.3: sent as ``Retry-After`` (seconds) when set.
    retry_after_seconds: int | None = None

    @property
    def uri(self) -> str:
        return f"{PROBLEM_TYPE_PREFIX}{self.slug}"


SYMBOL_NOT_FOUND = ProblemType("symbol-not-found", "Unknown symbol", 404, "SymbolNotFound")
HISTORY_PERIOD_LIMIT = ProblemType(
    "history-period-limit", "History range too old", 422, "HistoryPeriodLimit"
)
VALIDATION_ERROR = ProblemType("validation-error", "Invalid request", 422, "ValidationError")
INTERNAL_ERROR = ProblemType("internal-error", "Internal error", 500, "InternalError")
DLL_ERROR = ProblemType("dll-error", "The DLL refused the call", 502, "DllError")
MARKET_DATA_UNAVAILABLE = ProblemType(
    "market-data-unavailable",
    "Market data unavailable",
    503,
    "MarketDataUnavailable",
    retryable=True,
    retry_after_seconds=5,
)
HISTORY_TIMEOUT = ProblemType(
    "history-timeout", "History request timed out", 504, "HistoryTimeout", retryable=True
)

CATALOGUE: tuple[ProblemType, ...] = (
    SYMBOL_NOT_FOUND,
    HISTORY_PERIOD_LIMIT,
    VALIDATION_ERROR,
    INTERNAL_ERROR,
    DLL_ERROR,
    MARKET_DATA_UNAVAILABLE,
    HISTORY_TIMEOUT,
)

# Most specific first: ``ProfitError`` is the base of the others.
_EXCEPTION_PROBLEMS: tuple[tuple[type[ProfitError], ProblemType], ...] = (
    (UnknownSymbol, SYMBOL_NOT_FOUND),
    (HistoryPeriodLimit, HISTORY_PERIOD_LIMIT),
    (MarketDataUnavailable, MARKET_DATA_UNAVAILABLE),
    (HistoryTimeout, HISTORY_TIMEOUT),
    (ProfitError, DLL_ERROR),
)

INTERNAL_ERROR_DETAIL = "the bridge could not process the request; the cause is in its log"


class ProblemError(Exception):
    """Raised by a route to answer with one catalogue problem."""

    def __init__(
        self,
        problem_type: ProblemType,
        detail: str,
        *,
        errors: Sequence[Mapping[str, str]] | None = None,
    ) -> None:
        super().__init__(detail)
        self.problem_type = problem_type
        self.detail = detail
        self.errors = errors


def problem_body(
    problem_type: ProblemType,
    *,
    detail: str,
    instance: str | None = None,
    errors: Sequence[Mapping[str, str]] | None = None,
    nl_code: int | None = None,
) -> dict[str, object]:
    return _body(
        type_uri=problem_type.uri,
        title=problem_type.title,
        status=problem_type.status,
        code=problem_type.code,
        retryable=problem_type.retryable,
        detail=detail,
        instance=instance,
        errors=errors,
        nl_code=nl_code,
    )


def problem_headers(problem_type: ProblemType) -> dict[str, str]:
    if problem_type.retry_after_seconds is None:
        return {}
    return {"Retry-After": str(problem_type.retry_after_seconds)}


def problem_response(
    problem_type: ProblemType,
    *,
    detail: str,
    instance: str | None = None,
    errors: Sequence[Mapping[str, str]] | None = None,
    nl_code: int | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=problem_type.status,
        content=problem_body(
            problem_type, detail=detail, instance=instance, errors=errors, nl_code=nl_code
        ),
        headers=problem_headers(problem_type),
        media_type=PROBLEM_MEDIA_TYPE,
    )


def query_error(parameter: str, detail: str) -> ProblemError:
    """A query value that passed its own type check but not a rule across values."""
    return ProblemError(
        VALIDATION_ERROR,
        detail,
        errors=[{"in": "query", "parameter": parameter, "detail": detail}],
    )


def validation_errors(errors: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    """Pydantic's error list as the ``errors`` member, without its copy of the input."""
    items: list[dict[str, str]] = []
    for error in errors:
        location: Sequence[object] = error.get("loc", ())
        parts = [str(part) for part in location]
        source, path = (parts[0], parts[1:]) if parts else ("body", [])
        detail = str(error.get("msg", "invalid value"))
        if source != "body":
            items.append({"in": source, "parameter": ".".join(path), "detail": detail})
        else:
            items.append(
                {"pointer": "#" + "".join(f"/{_escape(p)}" for p in path), "detail": detail}
            )
    return items


def install_error_handlers(app: FastAPI) -> None:
    """After this no error leaves the app in another format."""
    for exception_class, problem_type in _EXCEPTION_PROBLEMS:
        app.add_exception_handler(exception_class, _catalogue_handler(problem_type))
    app.add_exception_handler(ProblemError, _handle_problem_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)


def _body(
    *,
    type_uri: str,
    title: str,
    status: int,
    code: str,
    retryable: bool,
    detail: str,
    instance: str | None,
    errors: Sequence[Mapping[str, str]] | None = None,
    nl_code: int | None = None,
) -> dict[str, object]:
    body: dict[str, object] = {"type": type_uri, "title": title, "status": status, "detail": detail}
    if instance is not None:
        body["instance"] = instance
    body["code"] = code
    body["retryable"] = retryable
    body["nl_code"] = nl_code
    if errors is not None:
        body["errors"] = [dict(error) for error in errors]
    return body


def _escape(segment: str) -> str:
    return segment.replace("~", "~0").replace("/", "~1")


def _catalogue_handler(
    problem_type: ProblemType,
) -> Callable[[Request, Exception], Awaitable[JSONResponse]]:
    async def handler(request: Request, exc: Exception) -> JSONResponse:
        nl_code = exc.nl_code if isinstance(exc, ProfitError) else None
        return problem_response(
            problem_type, detail=str(exc), instance=request.url.path, nl_code=nl_code
        )

    return handler


async def _handle_problem_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, ProblemError):  # pragma: no cover - registered for ProblemError
        raise exc
    return problem_response(
        exc.problem_type, detail=exc.detail, instance=request.url.path, errors=exc.errors
    )


async def _handle_http_exception(request: Request, exc: Exception) -> JSONResponse:
    """A status the framework raised itself (unknown path, wrong method): ``about:blank``.

    The exception's headers are kept: a 405 must carry ``Allow`` (RFC 9110 §15.5.6).
    """
    if not isinstance(exc, StarletteHTTPException):  # pragma: no cover
        raise exc
    return JSONResponse(
        status_code=exc.status_code,
        content=_body(
            type_uri=ABOUT_BLANK,
            title=HTTPStatus(exc.status_code).phrase,
            status=exc.status_code,
            code="error",
            retryable=False,
            detail=str(exc.detail),
            instance=request.url.path,
        ),
        headers=exc.headers,
        media_type=PROBLEM_MEDIA_TYPE,
    )


async def _handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):  # pragma: no cover
        raise exc
    errors = validation_errors(exc.errors())
    return problem_response(
        VALIDATION_ERROR,
        detail=f"the request has {len(errors)} invalid value(s); see errors",
        instance=request.url.path,
        errors=errors,
    )


async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """The body never quotes the exception: its text may hold a secret or a path.

    Starlette re-raises it after this response, so the server still logs the traceback.
    """
    del exc
    return problem_response(INTERNAL_ERROR, detail=INTERNAL_ERROR_DETAIL, instance=request.url.path)
