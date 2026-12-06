"""Error types for the Sportradar DataCore wrapper."""


class APIError(Exception):
    """Base class for all API wrapper errors."""


class AuthenticationError(APIError):
    """Authentication or token errors."""


class TransportError(APIError):
    """HTTP or network errors."""


class UnexpectedResponseError(APIError):
    """Unexpected or malformed API responses.

    ``status_code`` is the HTTP status when the answer was not 200, else None.
    """

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class NotFoundError(APIError):
    """Requested entity not found."""


class ValidationError(APIError):
    """Invalid user input or parameters."""


class StreamingError(APIError):
    """Streaming transport or protocol errors."""


class DependencyError(APIError):
    """Optional dependency required for a feature is not installed."""
