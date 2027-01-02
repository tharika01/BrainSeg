"""The one shape every API error has: a code for the website and a message for the person."""

from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException


class ErrorReply(BaseModel):
    """What every error looks like to the website."""

    code: str
    message: str


class ApiError(Exception):
    """A request we refuse or can't finish, with the reason in plain words."""

    def __init__(self, status: HTTPStatus, code: str, message: str) -> None:
        super().__init__(code)
        self.status = status
        self.reply = ErrorReply(code=code, message=message)


class StorageUnavailableError(ApiError):
    """Postgres or the file store didn't answer. The message names what we couldn't do."""

    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.SERVICE_UNAVAILABLE, "storage_unavailable", message)


INVALID_REQUEST = ErrorReply(
    code="invalid_request",
    message="This link doesn't look right. Go back to Cases and open it from there.",
)
UNEXPECTED_ERROR = ErrorReply(
    code="unexpected_error",
    message="Something went wrong on our side. Please try again.",
)


def _send(status: int, reply: ErrorReply) -> JSONResponse:
    return JSONResponse(reply.model_dump(), status_code=status)


def _refused(_: Request, error: Exception) -> JSONResponse:
    if not isinstance(error, ApiError):  # Starlette's types can't say which error arrives
        raise error
    return _send(error.status, error.reply)


def _invalid(_: Request, __: Exception) -> JSONResponse:
    return _send(HTTPStatus.UNPROCESSABLE_ENTITY, INVALID_REQUEST)


def _unknown_address(_: Request, error: Exception) -> JSONResponse:
    status = error.status_code if isinstance(error, HTTPException) else HTTPStatus.NOT_FOUND
    return _send(status, INVALID_REQUEST)


def _unexpected(_: Request, __: Exception) -> JSONResponse:
    # The server itself logs the cause. The person never sees it.
    return _send(HTTPStatus.INTERNAL_SERVER_ERROR, UNEXPECTED_ERROR)


def use_our_errors(app: FastAPI) -> None:
    """Make every error the app can return use the shared shape."""
    app.add_exception_handler(ApiError, _refused)
    app.add_exception_handler(RequestValidationError, _invalid)
    app.add_exception_handler(HTTPException, _unknown_address)
    app.add_exception_handler(Exception, _unexpected)
