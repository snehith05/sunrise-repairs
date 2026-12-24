"""One shape for every error: {"error": {"code": ..., "message": ..., "fields": {...}}}."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class ApiError(Exception):
    """Raise this anywhere to answer the caller with a clear error."""

    def __init__(self, status: int, code: str, message: str, fields: dict[str, str] | None = None):
        self.status = status
        self.body = {"error": {"code": code, "message": message}}
        if fields:
            self.body["error"]["fields"] = fields


def invalid_input(**fields: str) -> ApiError:
    """The caller sent something wrong. Names each field and what is wrong with it."""
    return ApiError(422, "invalid_input", "Some details are missing or not valid.", fields)


def add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    def api_error(request: Request, error: ApiError) -> JSONResponse:
        return JSONResponse(error.body, status_code=error.status)
