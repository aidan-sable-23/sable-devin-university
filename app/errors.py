"""Errors the services and routes raise; ``create_app`` turns them into JSON."""


class ApiError(Exception):
    status = 500


class Unauthorized(ApiError):
    status = 401


class Forbidden(ApiError):
    status = 403


class NotFound(ApiError):
    status = 404


class Conflict(ApiError):
    """Raised when a unique field is already taken."""

    status = 409
