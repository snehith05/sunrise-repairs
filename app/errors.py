"""One shape for every error: {"error": {"code": ..., "message": ..., "fields": {...}}}."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

log = logging.getLogger("uvicorn.error")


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


def invalid_json() -> ApiError:
    return ApiError(400, "invalid_json", "The request body is not valid JSON.")


def add_error_handlers(app: FastAPI) -> None:
    def answer(error: ApiError, headers: dict[str, str] | None = None) -> JSONResponse:
        return JSONResponse(error.body, status_code=error.status, headers=headers)

    @app.exception_handler(ApiError)
    def our_own_error(request: Request, error: ApiError) -> JSONResponse:
        return answer(error)

    @app.exception_handler(RequestValidationError)
    def wrong_input(request: Request, error: RequestValidationError) -> JSONResponse:
        problems = error.errors()
        if any(problem["type"] == "json_invalid" for problem in problems):
            return answer(invalid_json())
        return answer(invalid_input(**{str(problem["loc"][-1]): explain(problem) for problem in problems}))

    @app.exception_handler(HTTPException)
    def refused_by_the_framework(request: Request, error: HTTPException) -> JSONResponse:
        if error.status_code == 400:  # the body could not even be read as text
            return answer(invalid_json())
        code = error.detail.lower().replace(" ", "_")  # "Not Found" becomes not_found
        message = f"{error.detail}. See /docs for what this API can do."
        return answer(ApiError(error.status_code, code, message), error.headers)

    @app.exception_handler(OperationalError)
    def database_busy(request: Request, error: OperationalError) -> JSONResponse:
        log.error("The database could not answer", exc_info=error)
        busy = ApiError(503, "try_again", "The booking system is busy. It is safe to send the same request again.")
        return answer(busy, {"Retry-After": "1"})

    @app.exception_handler(Exception)
    def our_mistake(request: Request, error: Exception) -> JSONResponse:
        return answer(ApiError(500, "server_error", "Something went wrong on our side."))


def explain(problem: dict) -> str:
    """Say what is wrong in plain words."""
    if problem["loc"] == ("body",):
        return "Send a JSON object with slot, service, name and phone, and the header Content-Type: application/json."
    if problem["type"] == "missing":
        return "This is required."
    if problem["type"] == "string_type":
        return "Send this as text, in quotes."
    return problem["msg"].removeprefix("Value error, ")
