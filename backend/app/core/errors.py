"""Standard error shape and exception handlers.

Every error the API returns has the same body: ``{code, message, field_errors, request_id}``.
``request_id`` ties the error to its log/audit trail (set by the request-ID middleware). Business
code raises :class:`AppError`; validation errors and uncaught exceptions are translated to the
same shape by the handlers registered in :func:`install_error_handlers`.
"""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel


class FieldError(BaseModel):
    field: str
    message: str


class ErrorResponse(BaseModel):
    code: str
    message: str
    field_errors: list[FieldError] = []
    request_id: str | None = None


class AppError(Exception):
    """A business/application error with a stable ``code`` and an HTTP status."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        field_errors: list[FieldError] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.field_errors = field_errors or []


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _body(
    code: str, message: str, request_id: str | None, field_errors: list[FieldError] | None = None
) -> dict:
    return ErrorResponse(
        code=code, message=message, field_errors=field_errors or [], request_id=request_id
    ).model_dump()


def install_error_handlers(app: FastAPI) -> None:
    """Register handlers so every error path returns the standard shape."""

    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_body(exc.code, exc.message, _request_id(request), exc.field_errors),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        field_errors = [
            FieldError(
                field=".".join(str(p) for p in err["loc"] if p != "body"),
                message=err["msg"],
            )
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_body("validation_error", "Request validation failed",
                          _request_id(request), field_errors),
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        # Never leak internals; the request_id lets an operator find the logged traceback.
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_body("internal_error", "An unexpected error occurred", _request_id(request)),
        )
