"""Structured API errors and FastAPI exception handlers (docs/api-spec.md §1)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class ApiError(Exception):
    """Structured HTTP error returned as `{"error": {"code", "message", "details"}}`."""

    def __init__(
        self,
        code: str,
        status: int,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.status = status
        self.message = message
        self.details = details or {}


def invalid_id(field: str, value: str = "") -> ApiError:
    return ApiError(
        code="invalid_id",
        status=400,
        message=f"{field} contains illegal characters or format",
        details={"field": field, "value": value[:64]},
    )


def invalid_knob(message: str, details: dict[str, Any] | None = None) -> ApiError:
    return ApiError(code="invalid_knob", status=422, message=message, details=details)


def not_found(message: str, details: dict[str, Any] | None = None) -> ApiError:
    return ApiError(code="not_found", status=404, message=message, details=details)


def generation_failed(
    message: str = "internal server error", details: dict[str, Any] | None = None
) -> ApiError:
    return ApiError(code="generation_failed", status=500, message=message, details=details)


def budget_exceeded(
    message: str = "budget cap exceeded", details: dict[str, Any] | None = None
) -> ApiError:
    return ApiError(code="budget_exceeded", status=402, message=message, details=details)


def model_unavailable(
    message: str = "model unavailable", details: dict[str, Any] | None = None
) -> ApiError:
    return ApiError(code="model_unavailable", status=503, message=message, details=details)


def rate_limited(
    message: str = "rate limit exceeded", details: dict[str, Any] | None = None
) -> ApiError:
    return ApiError(code="rate_limited", status=429, message=message, details=details)


def mode_not_supported(
    message: str = "operation not supported in current mode",
    details: dict[str, Any] | None = None,
) -> ApiError:
    return ApiError(code="mode_not_supported", status=409, message=message, details=details)


def unauthorized(
    message: str = "missing or invalid bearer token",
    details: dict[str, Any] | None = None,
) -> ApiError:
    return ApiError(code="unauthorized", status=401, message=message, details=details)


def _error_payload(code: str, message: str, details: dict[str, Any]) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details}}


def install_handlers(app: FastAPI) -> None:
    """Install ApiError, RequestValidationError, and catch-all 500 handlers."""

    @app.exception_handler(ApiError)
    async def _handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status,
            content=_error_payload(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def _handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errs = exc.errors()
        for err in errs:
            loc = [str(p) for p in err.get("loc", ())]
            for field in ("item_id", "scene_id", "group_id", "image_sha256", "run_id"):
                if field in loc:
                    return JSONResponse(
                        status_code=400,
                        content=_error_payload(
                            "invalid_id",
                            f"{field} is invalid",
                            {"field": field},
                        ),
                    )
        return JSONResponse(
            status_code=422,
            content=_error_payload(
                "invalid_knob",
                "request validation failed",
                {"errors": errs[:5]},
            ),
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled API exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content=_error_payload("generation_failed", "internal server error", {}),
        )
