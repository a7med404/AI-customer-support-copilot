"""Maps failures to the contract's error responses (docs/api/tickets-analyze.md#errors).

| Failure | Status | Code |
|---|---|---|
| Request validation | 422 | `validation_error` (with `fields`) |
| `NoReplayRecordingError` | 422 | `no_replay_recording` |
| `InvalidProviderOutputError` | 502 | `llm_invalid_output` |
| `ProviderUnavailableError` | 503 | `llm_unavailable` |
| `TicketNotFoundError` | 404 | `ticket_not_found` |
| `TicketStoreFullError` | 409 | `ticket_store_full` |
| Anything else | 500 | `internal_error` |

Responses carry no internal details. Logs carry the error type and request ID, never ticket
content (security NFR5); for `ProviderUnavailableError` they also carry its message, which
gives the cause (HTTP status, OpenAI error code and request ID) and never the API key.
"""

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from supportpilot.api.v1.schemas import ErrorCode, ErrorDetail, ErrorResponse, FieldError
from supportpilot.domain.errors import (
    InvalidProviderOutputError,
    NoReplayRecordingError,
    ProviderUnavailableError,
    TicketNotFoundError,
    TicketStoreFullError,
)

logger = logging.getLogger("supportpilot.api")

_PROVIDER_ERRORS: dict[type[Exception], tuple[int, ErrorCode, str]] = {
    NoReplayRecordingError: (
        422,
        ErrorCode.NO_REPLAY_RECORDING,
        "Replay mode has no recorded analysis for this ticket.",
    ),
    InvalidProviderOutputError: (
        502,
        ErrorCode.LLM_INVALID_OUTPUT,
        "The analysis model returned an invalid result.",
    ),
    ProviderUnavailableError: (
        503,
        ErrorCode.LLM_UNAVAILABLE,
        "The analysis model is unavailable.",
    ),
}


def _response(
    status: int, code: ErrorCode, message: str, fields: list[FieldError] | None = None
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorDetail(code=code, message=message, request_id=str(uuid.uuid4()), fields=fields)
    )
    return JSONResponse(status_code=status, content=body.model_dump(mode="json", exclude_none=True))


def _field_errors(error: RequestValidationError) -> list[FieldError]:
    """One entry per invalid request field. Whole-body problems (malformed JSON, not an object)
    have no field and are described by the overall message instead."""
    fields = []
    for item in error.errors():
        location = item["loc"]
        if len(location) >= 2 and location[0] == "body" and isinstance(location[1], str):
            message = str(item["msg"]).removeprefix("Value error, ")
            fields.append(FieldError(field=location[1], message=message))
    return fields


async def _validation_error(request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)
    fields = _field_errors(error)
    if fields:
        message = f"The request has {len(fields)} invalid field(s)."
    else:
        message = "The request body must be a JSON object matching the API contract."
    return _response(422, ErrorCode.VALIDATION_ERROR, message, fields)


async def _provider_error(request: Request, error: Exception) -> JSONResponse:
    status, code, message = next(
        mapping for error_type, mapping in _PROVIDER_ERRORS.items() if isinstance(error, error_type)
    )
    if isinstance(error, ProviderUnavailableError):
        # Its message is written to be log-safe (status, OpenAI error code, request ID).
        # Other provider messages may quote model output, which can echo ticket text.
        logger.warning("analysis failed: %s (%s: %s)", code, type(error).__name__, error)
    else:
        logger.warning("analysis failed: %s (%s)", code, type(error).__name__)
    return _response(status, code, message)


_TICKET_ERRORS: dict[type[Exception], tuple[int, ErrorCode, str]] = {
    TicketNotFoundError: (404, ErrorCode.TICKET_NOT_FOUND, "No ticket with this ID."),
    TicketStoreFullError: (
        409,
        ErrorCode.TICKET_STORE_FULL,
        "The ticket store is full (demo limit of 1,000 tickets).",
    ),
}


async def _ticket_error(request: Request, error: Exception) -> JSONResponse:
    status, code, message = next(
        mapping for error_type, mapping in _TICKET_ERRORS.items() if isinstance(error, error_type)
    )
    return _response(status, code, message)


async def _unexpected_error(request: Request, error: Exception) -> JSONResponse:
    logger.error("unexpected error: %s", type(error).__name__)
    return _response(500, ErrorCode.INTERNAL_ERROR, "An unexpected error occurred.")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, _validation_error)
    for error_type in _PROVIDER_ERRORS:
        app.add_exception_handler(error_type, _provider_error)
    for error_type in _TICKET_ERRORS:
        app.add_exception_handler(error_type, _ticket_error)
    app.add_exception_handler(Exception, _unexpected_error)


ERROR_RESPONSES: dict[int | str, dict] = {
    422: {"model": ErrorResponse, "description": "validation_error or no_replay_recording"},
    500: {"model": ErrorResponse, "description": "internal_error"},
    502: {"model": ErrorResponse, "description": "llm_invalid_output"},
    503: {"model": ErrorResponse, "description": "llm_unavailable"},
}
"""For the route's OpenAPI documentation (and so the generated TypeScript types)."""

TICKET_ERROR_RESPONSES: dict[int | str, dict] = {
    404: {"model": ErrorResponse, "description": "ticket_not_found"},
}
