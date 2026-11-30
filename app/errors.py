"""Errors the services and routes raise; ``create_app`` turns them into JSON."""
from typing import Any


class ApiError(Exception):
    status = 500

    def payload(self) -> dict[str, Any]:
        return {"error": str(self)}


class ValidationFailed(ApiError):
    status = 400

    def __init__(self, errors: list[dict[str, Any]]) -> None:
        super().__init__("validation failed")
        self.errors = errors

    def payload(self) -> dict[str, Any]:
        return {"errors": self.errors}


class Unauthorized(ApiError):
    status = 401


class Forbidden(ApiError):
    status = 403


class NotFound(ApiError):
    status = 404


class Conflict(ApiError):
    """Raised when a unique field is already taken."""

    status = 409
