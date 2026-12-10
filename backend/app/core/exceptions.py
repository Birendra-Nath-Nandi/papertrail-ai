from __future__ import annotations


class AppError(Exception):
    """Base error mapped to a JSON API response by the app exception handler."""

    status_code = 400
    default_message = "Request could not be completed."

    def __init__(self, message: str | None = None, *, code: str | None = None) -> None:
        self.message = message or self.default_message
        self.code = code or self.__class__.__name__
        super().__init__(self.message)


class NotFoundError(AppError):
    status_code = 404
    default_message = "The requested resource was not found."


class ConflictError(AppError):
    status_code = 409
    default_message = "The request conflicts with the current state."


class UnsupportedFileError(AppError):
    status_code = 415
    default_message = "Only PDF files are supported."


class FileTooLargeError(AppError):
    status_code = 413
    default_message = "The uploaded file is too large."


class UnprocessableError(AppError):
    status_code = 422
    default_message = "The request could not be processed."


class ServiceUnavailableError(AppError):
    status_code = 503
    default_message = "A required service is temporarily unavailable."
